"""The small checks, each on a small tree or repository with the faults they know."""

import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import check_docs  # noqa: E402
import check_pr  # noqa: E402
import gates  # noqa: E402
import remove_worktree  # noqa: E402

GOOD = {
    "docs/08-open-questions.md": "### Q-A — Open\nQ-A again, in a sentence\n**Q-B — Answered**\n",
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

    def test_a_letter_spent_twice_is_named(self):
        twice = {"docs/08-open-questions.md": "### Q-A — New\n\n**Q-A — Old**\n"}
        self.assertIn("Q-A is there twice", "".join(self.problems(**twice)))

    def test_a_link_into_the_fleet_counts_once_the_fleet_is_there(self):
        self.assertIn("no such heading", "".join(self.problems(**{".claude/agents/CLAUDE.md": "# F\n"})))


def git(*args):
    who = ["-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.fsmonitor=false"]
    done = subprocess.run(["git", *who, *args], capture_output=True, text=True, check=True)
    return done.stdout.strip()


def commit(name):
    Path(name).parent.mkdir(exist_ok=True)
    with open(name, "a", encoding="utf-8") as file:
        file.write("x\n")
    git("add", name)
    git("commit", "-qm", name)
    return git("rev-parse", "HEAD")


class PullRequest(unittest.TestCase):
    """One history: a branch that was reviewed, noted, given main again, and then fixed."""

    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.addClassCleanup(os.chdir, os.getcwd())
        os.chdir(tmp.name)
        for name in [n for n in os.environ if n.startswith("GIT_")]:
            cls.addClassCleanup(os.environ.__setitem__, name, os.environ.pop(name))
        git("init", "-qb", "main")
        commit("start.py")
        git("switch", "-qc", "work")
        cls.read = commit("mine.py")
        cls.noted = commit("notes.md")
        git("switch", "-q", "main")
        commit("theirs.py")
        git("switch", "-q", "work")
        git("merge", "-q", "--no-edit", "main")
        cls.merged = git("rev-parse", "HEAD")
        cls.fixed = commit("mine.py")
        git("switch", "-qc", "back", cls.read)
        commit("other.py")
        cls.both = commit("mine.py")
        git("rm", "-q", "other.py")
        git("commit", "-qm", "set back")
        git("switch", "-qc", "product", "main")
        commit("api/x.py")
        git("switch", "-q", "main")
        git("merge", "-q", "product")
        git("switch", "-qc", "gate")
        commit("scripts/check.py")
        git("switch", "-qc", "moved", "main")
        git("mv", "api/x.py", "x.py")
        git("commit", "-qm", "moved")

    def why(self, text, head=None, heading="## Review"):
        body = f"# A review of things\r\n\n{heading}\n\n{text}\n\n## Next\nReviewed at `{self.fixed}`\n"
        return check_pr.problem(body, "main", head or self.merged)

    def test_a_review_counts_until_the_branchs_own_code_changes(self):
        text = f"Reviewed at `{self.read[:12]}`."
        self.assertIsNone(self.why(text, self.noted))
        self.assertIsNone(self.why(text, self.merged))
        self.assertIsNone(self.why(text, heading="## Review pass"))
        self.assertIn("mine.py", self.why(text, self.fixed))
        for between in ("", "\n### 1. A finding\n", "\n#23 is this.\n", "\n```\n# a\n```\n"):
            with self.subTest(between):
                self.assertIsNone(self.why(f"{text}{between}\nFolded at `{self.fixed}`.", self.fixed))

    def test_words_against_it_and_a_file_set_back_are_seen(self):
        text = f"Reviewed at `{self.read}`. The fixes are not {{}} at `{self.fixed}` yet."
        self.assertIn("mine.py", self.why(text.format("reviewed"), self.fixed))
        self.assertIn("mine.py", self.why(text.format("folded"), self.fixed))
        self.assertIn("mine.py", self.why(f"{text}\nNot yet folded at `{self.fixed}`.", self.fixed))
        self.assertIn("other.py", self.why(f"Reviewed at `{self.both}`.", "back"))

    def test_a_reason_for_no_review_counts_only_alone_and_when_it_is_one(self):
        for text in ("**Not run:** one typo.", "Not run: to begin with, it moves one line."):
            self.assertIsNone(self.why(text))
        for text in (
            "", "Looks good.", "Not run yet.", "Not run:", "Not run: to be filled", "Not run: -",
            "Not run: not yet.", "Not run: will follow", "Not run: <why>",
        ):
            with self.subTest(text):
                self.assertIsNotNone(self.why(text))
        stale = f"Reviewed at `{self.read}`.\n- Not run: Postgres, for want of Docker"
        self.assertIn("mine.py", self.why(stale, self.fixed))
        self.assertIn("api/x.py", self.why("Not run: only moves a file.", "moved"))
        self.assertIn("scripts/check.py", self.why("Not run: small.", "gate"))

    def test_a_commit_of_another_branch_or_no_section_is_refused(self):
        self.assertIn("no commit of this", self.why(f"Reviewed at `{git('rev-parse', 'product')}`."))
        self.assertIn("nothing under", check_pr.problem("", "main", self.merged))

    def test_one_that_waits_or_goes_elsewhere_is_refused(self):
        pr = {"body": "", "base": {"ref": "main"}, "head": {"sha": self.merged}}
        for said, state, why in (
            ("Merge after #7.", "open", "waits on #7, which is open"),
            ("**Merge after** #7", "open", "waits on #7"),
            ("Merge after #7 and a/b#8", "closed", "waits on a/b#8"),
            ("Merge after a/b#26", "closed", "waits on a/b#26"),
            ("Merge after #7.", "closed", "nothing under a heading"),
        ):
            with self.subTest(said), mock.patch.object(check_pr, "state", return_value=state):
                self.assertIn(why, check_pr.refusal({**pr, "body": said}))
        self.assertIn("into side", check_pr.refusal({**pr, "base": {"ref": "side"}}))


class Worktree(unittest.TestCase):
    """A real repository, since what matters is what git answers."""

    def test_what_exists_nowhere_else_is_named(self):
        folder = tempfile.TemporaryDirectory()
        tmp = folder.name
        # Left before it is deleted: Windows deletes no folder that somebody stands in.
        self.addCleanup(folder.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        with mock.patch.dict(os.environ):
            for name in [n for n in os.environ if n.startswith("GIT_")]:
                del os.environ[name]
            os.chdir(tmp)
            git("init", "-qb", "main", "fleet")
            os.chdir("fleet")
            commit("agent.md")
            os.chdir(tmp)
            git("init", "-qb", "main", "tree")
            os.chdir("tree")
            Path(".gitignore").write_text(".env\nnode_modules/\n", encoding="utf-8")
            commit(".gitignore")
            git("-c", "protocol.file.allow=always", "clone", "-q", "../fleet", ".claude/agents")
            Path(".git/info/exclude").write_text(".claude/\n", encoding="utf-8")
            Path("node_modules").mkdir()
            Path("node_modules/a").touch()
            held = remove_worktree.held
            self.assertIn(".claude", held("."))
            remove_worktree.MADE_AGAIN.add(".claude")
            self.addCleanup(remove_worktree.MADE_AGAIN.discard, ".claude")
            self.assertIsNone(held("."))
            for name in (".env", "new.txt"):
                Path(name).touch()
                self.assertIn(name, held("."))
                os.remove(name)
            git("checkout", "-q", "--detach")
            commit("alone.py")
            self.assertIn("on no branch", held("."))
            git("checkout", "-q", "main")
            os.chdir(".claude/agents")
            commit("agent.md")
            os.chdir(Path(tmp, "tree"))
            self.assertIn("not pushed", held("."))
            git("-C", ".claude/agents", "reset", "-q", "--hard", "origin/main")
            self.assertIn("not pushed", held("."))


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
