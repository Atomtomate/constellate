"""`infra/ready.py` installs once, again only when a list changed, and never hides a failure.

Stdlib-only (`unittest`); run with `python -m unittest discover infra/tests`. Nothing is
installed here: the commands are recorded instead. The real run is the last step of
`.github/workflows/infra.yml`.
"""

import contextlib
import io
import os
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
        self.asks = self.root / "api" / "pyproject.toml"
        self.asks.write_text('requires-python = ">=3.13"', encoding="ascii")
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
            tools.mkdir(parents=True, exist_ok=True)
            (tools / ("pip.exe" if os.name == "nt" else "pip")).touch()
        if "ci" in args:
            (self.root / "web" / "node_modules").mkdir(exist_ok=True)

    def test_the_api_environment_is_made_once(self):
        self.assertEqual(ready.api(self.root), "installed")
        self.assertRegex(self.ran[0], r"3\.13( python)? -m venv")  # `uv` starts it by name
        self.assertEqual(len(self.ran), 2)  # the environment, then the install into it
        self.assertEqual(ready.api(self.root), "already installed")
        self.assertEqual(len(self.ran), 2)

    def test_a_changed_list_installs_again_into_the_same_environment(self):
        ready.api(self.root)
        self.asks.write_text('requires-python = ">=3.13" # more', encoding="ascii")
        self.assertEqual(ready.api(self.root), "installed")
        self.assertEqual(sum("venv" in line.split() for line in self.ran), 1)
        self.assertEqual(sum("install" in line.split() for line in self.ran), 2)

    def test_an_environment_cut_short_is_made_again(self):
        # `venv` writes its `python` first and pip last.
        tools = self.root / "api" / ".venv" / ("Scripts" if os.name == "nt" else "bin")
        tools.mkdir(parents=True)
        (tools / ("python.exe" if os.name == "nt" else "python")).touch()
        self.assertEqual(ready.api(self.root), "installed")
        self.assertEqual(len(self.ran), 2)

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


class GitTest(unittest.TestCase):
    """The parts that git does."""

    def test_the_hooks_are_on_over_what_the_worktree_was_told_before(self):
        # Only the scratch repository's own config counts, not the machine's or a calling hook's.
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
        with tempfile.TemporaryDirectory() as root, mock.patch.dict(os.environ, env, clear=True):
            ready._run(["git", "init", "--quiet"], root)
            for level in ("--local", "--worktree"):
                ready._run(["git", "config", level, "core.hooksPath", "gone/.githooks"], root)
                ready.hooks(root)
                said = ready._run(["git", "config", "core.hooksPath"], root)
                self.assertEqual(said, ".githooks\n")
            # Without it git refuses the second level in a clone that has several worktrees.
            said = ready._run(["git", "config", "extensions.worktreeConfig"], root)
            self.assertEqual(said, "true\n")

    def test_only_the_recorded_commit_makes_the_fleet_ready(self):
        # The hook ends 0 whatever happened; what it said is the reason git's answer lacks.
        there, empty, elsewhere = " 98919f8 agents", "-98919f8 agents", "+3970c09 agents"
        with mock.patch.object(ready, "_run", side_effect=[there]):
            self.assertEqual(ready.fleet(ready.ROOT), "already there")
        with mock.patch.object(ready, "_run", side_effect=[elsewhere, "", there]):
            self.assertEqual(ready.fleet(ready.ROOT), "fetched")
        with mock.patch.object(ready, "_run", side_effect=[empty, "unreachable", empty]):
            with self.assertRaisesRegex(ready.PartFailedError, "unreachable"):
                ready.fleet(ready.ROOT)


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

        parts = {"hooks": lambda root: "on", "api": broken, "web": lambda root: "in"}
        code, said = self.run_main(parts)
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


if __name__ == "__main__":
    unittest.main()
