"""The small checks, each on a small tree or repository with the faults they know."""

import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import check_docs  # noqa: E402
import check_pr  # noqa: E402
import gates  # noqa: E402

GOOD = {
    "docs/adr/README.md": "## Accepted\n| [0001](0001-a.md) | A |\n## Parked\n| [0010](0010-b.md) |\n",
    "docs/adr/0000-template.md": "# ADR-0000\n- **Status:** Proposed | Accepted\n",
    "docs/adr/0001-a.md": "# One\n- **Status:** Accepted\n",
    "docs/adr/0010-b.md": "# Ten\n- **Status:** Parked\n",
    "a.md": "# Top\n[a](#top) [b](docs/adr/0001-a.md#one) ADR-0010 `ADR-0009` [w](https://x.y)\n"
    "[fleet](.claude/agents/CLAUDE.md#gone)\n",
}


class Documents(unittest.TestCase):
    def problems(self, **changes):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            for name, text in {**GOOD, **changes}.items():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(text, encoding="utf-8")
            return check_docs.check(root, sorted(root.rglob("*.md")))

    def test_a_sound_tree_has_no_problem(self):
        self.assertEqual(self.problems(), [])

    def test_each_fault_is_named(self):
        for fault, said in {
            "[x](gone.md)": "no such file: gone.md",
            "[x](#gone)": "no such heading: #gone",
            "[x](docs/adr/0001-a.md#gone)": "no such heading",
            "ADR-0002": "ADR-0002 does not exist",
        }.items():
            with self.subTest(fault):
                self.assertIn(said, "".join(self.problems(**{"a.md": fault})))

    def test_an_adr_under_another_status_or_not_listed_is_named(self):
        other = {"docs/adr/README.md": GOOD["docs/adr/README.md"].replace("Accepted", "Proposed")}
        self.assertIn("ADR-0001 is Accepted", "".join(self.problems(**other)))
        self.assertIn("listed: None", "".join(self.problems(**{"docs/adr/README.md": "## Parked\n"})))

    def test_a_link_into_the_fleet_counts_once_the_fleet_is_there(self):
        self.assertIn("no such heading", "".join(self.problems(**{".claude/agents/CLAUDE.md": "# F\n"})))


class PullRequest(unittest.TestCase):
    """A repository with main, and a branch that was reviewed, fixed and given main again."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.tmp.name)
        for name in [n for n in os.environ if n.startswith("GIT_")]:
            self.addCleanup(os.environ.__setitem__, name, os.environ.pop(name))
        self.git("init", "-qb", "main")
        self.commit("start.py")
        self.git("switch", "-qc", "work")
        self.reviewed = self.commit("mine.py")

    def git(self, *args):
        who = ["-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.fsmonitor=false"]
        done = subprocess.run(["git", *who, *args], capture_output=True, text=True, check=True)
        return done.stdout.strip()

    def commit(self, name):
        with open(name, "a", encoding="utf-8") as file:
            file.write("x\n")
        self.git("add", name)
        self.git("commit", "-qm", name)
        return self.git("rev-parse", "HEAD")

    def why(self, text):
        return check_pr.problem(f"What it is\n\n## Review\n\n{text}\n\n## Next\n", "main", "HEAD")

    def test_what_was_reviewed_or_why_not_has_to_be_said(self):
        self.assertIsNone(self.why(f"Reviewed at `{self.reviewed[:12]}`. Nothing found."))
        self.assertIsNone(self.why("**Not run:** one typo."))
        self.assertIn("names no commit", self.why("Looks good."))
        self.assertIn("names no commit", self.why("Not run:"))
        self.assertIn("no section", check_pr.problem("", "main", "HEAD"))
        self.assertIn("no commit of this", self.why("Reviewed at `0123456789ab`."))

    def test_code_after_the_review_has_to_be_named_and_words_do_not(self):
        text = f"Reviewed at `{self.reviewed}`."
        self.commit("notes.md")
        self.assertIsNone(self.why(text))
        fixed = self.commit("mine.py")
        self.assertIn("mine.py", self.why(text))
        self.assertIsNone(self.why(f"{text} Folded at `{fixed}`."))

    def test_what_main_brought_in_was_reviewed_there(self):
        self.git("switch", "-q", "main")
        self.commit("theirs.py")
        self.git("switch", "-q", "work")
        self.git("merge", "-q", "--no-edit", "main")
        self.assertIsNone(self.why(f"Reviewed at `{self.reviewed}`."))


class Gates(unittest.TestCase):
    def areas(self, *paths, staged=False):
        return {area for area, _ in gates.due(list(paths), staged)} - {"record"}

    def test_a_change_runs_its_own_area(self):
        self.assertEqual(self.areas("docs/a.md"), set())
        self.assertEqual(self.areas("api/src/x.py"), {"api"})
        self.assertEqual(self.areas("api/openapi.json"), {"api", "web"})
        self.assertEqual(self.areas("web/src/x.ts", staged=True), set())

    def test_the_build_triggers_on_the_same_paths_and_runs_the_same_commands(self):
        for area, (triggers, _, _, checks) in gates.AREAS.items():
            text = (ROOT / f".github/workflows/{area}.yml").read_text("utf-8")
            with self.subTest(area):
                paths = set(re.findall(r'^      - "(.+)"$', text, re.M))
                self.assertEqual(paths, set() if area == "record" else set(triggers))
                for _, command in checks:
                    self.assertRegex(text, rf"(?m)^\s*(- )?run: {re.escape(command)}$")


if __name__ == "__main__":
    unittest.main()
