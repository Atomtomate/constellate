"""`infra/ready.py` installs once, again only when a list changed, and never hides a failure.

Stdlib-only (`unittest`); run with `python -m unittest discover infra/tests`. Nothing is
installed here: the commands are recorded instead. The real run is the last step of
`.github/workflows/infra.yml`.
"""

import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import ready  # noqa: E402


class InstallTest(unittest.TestCase):
    """The two installs, in a scratch tree, with their commands recorded instead of run."""

    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        (self.root / "api").mkdir()
        (self.root / "web").mkdir()
        (self.root / "api" / "pyproject.toml").write_text("one", encoding="ascii")
        (self.root / "web" / "package-lock.json").write_text("one", encoding="ascii")
        self.ran = []
        patch = mock.patch.object(ready, "_run", self.record)
        patch.start()
        self.addCleanup(patch.stop)

    def record(self, args, cwd):
        """Note the command, and leave behind what the real one would."""
        self.ran.append(" ".join(args))
        if "venv" in args:
            tools = Path(args[-1]) / ("Scripts" if os.name == "nt" else "bin")
            tools.mkdir(parents=True)
            (tools / ("python.exe" if os.name == "nt" else "python")).touch()
        if "ci" in args:
            (self.root / "web" / "node_modules").mkdir(exist_ok=True)

    def test_the_api_environment_is_made_once(self):
        self.assertEqual(ready.api(self.root), "installed")
        self.assertEqual(len(self.ran), 2)  # the environment, then the install into it
        self.assertEqual(ready.api(self.root), "already installed")
        self.assertEqual(len(self.ran), 2)

    def test_a_changed_list_installs_again_into_the_same_environment(self):
        ready.api(self.root)
        (self.root / "api" / "pyproject.toml").write_text("two", encoding="ascii")
        self.assertEqual(ready.api(self.root), "installed")
        self.assertEqual(sum("venv" in line.split() for line in self.ran), 1)
        self.assertEqual(sum("install" in line.split() for line in self.ran), 2)

    def test_the_web_packages_follow_their_lock_file(self):
        self.assertEqual(ready.web(self.root), "installed")
        self.assertEqual(ready.web(self.root), "already installed")
        (self.root / "web" / "package-lock.json").write_text("two", encoding="ascii")
        self.assertEqual(ready.web(self.root), "installed")

    def test_an_install_that_failed_is_tried_again(self):
        with mock.patch.object(ready, "_run", side_effect=ready.PartFailedError("no network")):
            with self.assertRaises(ready.PartFailedError):
                ready.web(self.root)
        self.assertEqual(ready.web(self.root), "installed")


class HooksTest(unittest.TestCase):
    """The hooks are switched on in a clone without them, and left alone where they are on."""

    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        # Only this repository's own config counts, not the machine's or a calling hook's.
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        patch = mock.patch.dict(os.environ, env, clear=True)
        patch.start()
        self.addCleanup(patch.stop)
        self.git("init", "--quiet")
        (self.root / ".githooks").mkdir()

    def git(self, *args):
        """Run git in the scratch repository and return what it printed."""
        return subprocess.run(
            ["git", *args], cwd=self.root, capture_output=True, text=True, check=True
        ).stdout.strip()

    def test_a_new_clone_gets_them(self):
        self.assertEqual(ready.hooks(self.root), "switched on")
        self.assertEqual(self.git("config", "core.hooksPath"), ".githooks")

    def test_an_absolute_path_that_exists_stays(self):
        self.git("config", "core.hooksPath", str(self.root / ".githooks"))
        self.assertEqual(ready.hooks(self.root), "already on")

    def test_a_path_to_anything_else_is_replaced(self):
        (self.root / "elsewhere").mkdir()
        for path in (self.root / "gone" / ".githooks", self.root / "elsewhere"):
            self.git("config", "core.hooksPath", str(path))
            self.assertEqual(ready.hooks(self.root), "switched on")


class CommandTest(unittest.TestCase):
    """The command as it is typed."""

    def run_main(self, parts, *argv):
        """Run `main` over stand-in parts; its exit code and what it printed."""
        out = io.StringIO()
        with mock.patch.object(ready, "PARTS", parts), contextlib.redirect_stdout(out):
            return ready.main(list(argv)), out.getvalue()

    def test_a_failure_is_said_and_the_other_parts_still_run(self):
        def broken(root):
            raise ready.PartFailedError("no network")

        code, said = self.run_main({"hooks": lambda root: "on", "api": broken, "web": lambda r: "in"})
        self.assertEqual(code, 1)
        self.assertIn("api: FAILED\n    no network", said)
        self.assertIn("web: in", said)

    def test_only_the_named_part_runs(self):
        code, said = self.run_main({"api": lambda root: "in", "web": lambda root: "in"}, "web")
        self.assertEqual((code, "api" in said), (0, False))

    def test_an_unknown_part_is_refused(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            ready.main(["wed"])

    def test_a_missing_tool_is_named(self):
        with self.assertRaisesRegex(ready.PartFailedError, "no-such-tool is not installed"):
            ready._run(["no-such-tool"], ready.ROOT)


class VersionTest(unittest.TestCase):
    def test_the_python_version_is_the_one_the_api_asks_for(self):
        asked = (ready.ROOT / "api" / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn(f'requires-python = ">={ready.PYTHON}"', asked)


if __name__ == "__main__":
    unittest.main()
