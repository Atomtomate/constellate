"""The small checks, each on a small tree or repository with the faults they know."""

import os
import re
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
import git_cmd  # noqa: E402
import remove_worktree  # noqa: E402

GOOD = {
    "docs/08-open-questions.md": "### Q-A — Open\nQ-A again, in a sentence\n**Q-B — Answered**\n",
    "docs/adr/README.md": "## Accepted\n| [0001](0001-a.md) | A |\n## Parked\n"
    "| [0010](0010-b.md) |\n",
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
            '[x](gone.md "A title")': "no such file: gone.md",
            "![x](gone.png)": "no such file: gone.png",
            "[x](#gone)": "no such heading: #gone",
            "[x](docs/adr/0001-a.md#gone)": "no such heading",
            "ADR-0002": "ADR-0002 does not exist",
        }.items():
            with self.subTest(fault):
                self.assertIn(said, "".join(self.problems(**{"a.md": fault})))

    def test_an_adr_under_another_status_or_not_listed_is_named(self):
        other = {"docs/adr/README.md": GOOD["docs/adr/README.md"].replace("Accepted", "Proposed")}
        self.assertIn("ADR-0001 is Accepted", "".join(self.problems(**other)))
        none = {"docs/adr/README.md": "## Parked\n"}
        self.assertIn("listed: None", "".join(self.problems(**none)))

    def test_a_letter_spent_twice_is_named(self):
        twice = {"docs/08-open-questions.md": "### Q-A — New\n\n**Q-A — Old**\n"}
        self.assertIn("Q-A is there twice", "".join(self.problems(**twice)))

    def test_a_link_into_the_fleet_counts_once_the_fleet_is_there(self):
        there = {".claude/agents/CLAUDE.md": "# F\n"}
        self.assertIn("no such heading", "".join(self.problems(**there)))


def git(*args):
    return git_cmd.out("-c", "user.name=t", "-c", "user.email=t@t", *args)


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
        git("switch", "-qc", "pointer", cls.read)
        git("update-index", "--add", "--cacheinfo", f"160000,{cls.read},.claude/agents")
        git("commit", "-qm", "the fleet's pointer")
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
        git("switch", "-qc", "accent", "main")
        commit("api/müller.json")
        git("switch", "-qc", "moved", "main")
        git("mv", "api/x.py", "x.py")
        git("commit", "-qm", "moved")
        git("switch", "-qc", "paper", "pointer")
        git("rm", "-q", "mine.py")
        commit("notes.md")

    def why(self, text, head=None, heading="## Review"):
        after = f"## Next\nReviewed at `{self.fixed}`\n"
        body = f"# A review of things\r\n\n{heading}\n\n{text}\n\n{after}"
        return check_pr.problem(body, "main", head or self.merged)

    def test_a_review_counts_until_the_branchs_own_code_changes(self):
        text = f"Reviewed at `{self.read[:12]}`."
        self.assertIsNone(self.why(text, self.noted))
        self.assertIsNone(self.why(text, self.merged))
        self.assertIsNone(self.why(text, heading="## Review pass"))
        self.assertIn("mine.py", self.why(text, self.fixed))
        for said in (", folded at", " and folded at", ".\nFolded at", "**, folded at **"):
            with self.subTest(said):
                self.assertIsNone(self.why(f"{text[:-1]}{said} `{self.fixed}`.", self.fixed))

    def test_the_fleets_pointer_may_move_after_the_review(self):
        self.assertIsNone(self.why(f"Reviewed at `{self.read}`.", "pointer"))

    def test_a_fold_counts_in_the_opening_alone_and_a_file_set_back_is_seen(self):
        for said in (
            ". Not yet folded at", ". None of the findings is folded at", ", not folded at",
            ". One was not reproduced, four are folded at", ".\n\n### 1.\nFolded at",
        ):
            with self.subTest(said):
                why = self.why(f"Reviewed at `{self.read}`{said} `{self.fixed}`.", self.fixed)
                self.assertIn("mine.py", why)
                self.assertIn("folded at `<commit>`", why)
        self.assertIn("other.py", self.why(f"Reviewed at `{self.both}`.", "back"))

    def test_a_reason_for_no_review_counts_only_alone_and_when_it_is_one(self):
        for text in ("**Not run:** one typo.", "Not run: to begin with, it moves one line."):
            self.assertIsNone(self.why(text, "paper"))
        for text in (
            "", "Looks good.", "Not run yet.", "Not run:", "Not run: to be filled", "Not run: -",
            "Not run: not yet.", "Not run: will follow", "Not run: <why>",
        ):
            with self.subTest(text):
                self.assertIsNotNone(self.why(text, "paper"))
        stale = f"Reviewed at `{self.read}`.\n- Not run: Postgres, for want of Docker"
        self.assertIn("mine.py", self.why(stale, self.fixed))
        self.assertIn("api/x.py", self.why("Not run: only moves a file.", "moved"))
        self.assertIn("scripts/check.py", self.why("Not run: small.", "gate"))
        self.assertIn("api/müller.json", self.why("Not run: a fixture.", "accent"))
        self.assertIn("mine.py", self.why("Not run: a file no list would name."))
        self.assertIn("still to come: 'not needed", self.why("Not run: not needed, typo.", "paper"))

    def test_a_commit_of_another_branch_or_no_section_is_refused(self):
        other = git("rev-parse", "product")
        self.assertIn("no commit of this", self.why(f"Reviewed at `{other}`."))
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

    def test_the_build_asks_a_ready_pull_request_about_its_review(self):
        text = (ROOT / ".github/workflows/record.yml").read_text("utf-8")
        for part in ("edited, ready_for_review]", "fetch-depth: 0", "python scripts/check_pr.py"):
            self.assertIn(part, text)

    def test_git_forgets_a_hooks_repository_and_keeps_what_the_machine_is_told(self):
        told = {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "told.here"}
        with tempfile.TemporaryDirectory() as tmp:
            here, elsewhere = Path(tmp, "here").resolve(), Path(tmp, "elsewhere").resolve()
            here.mkdir()
            elsewhere.mkdir()
            hook = {"GIT_CONFIG_VALUE_0": "yes", "GIT_INDEX_FILE": str(elsewhere / "index")}
            hook |= dict.fromkeys(("GIT_DIR", "GIT_WORK_TREE"), str(elsewhere))
            with mock.patch.dict(os.environ, {**told, **hook}):
                git_cmd.out("init", "-q", cwd=here)
                (here / "a").touch()
                git_cmd.out("add", "a", cwd=here)
                self.assertEqual(git_cmd.out("ls-files", cwd=here), "a")
                self.assertEqual(list(elsewhere.iterdir()), [])
                self.assertEqual(git_cmd.out("config", "told.here", cwd=here), "yes")
                self.assertEqual(git_cmd.out("config", "core.fsmonitor", cwd=here), "false")

    def test_a_check_that_names_a_file_of_its_folder_finds_it(self):
        for area, (_, folder, _, checks) in gates.AREAS.items():
            for _, command in checks:
                tool = command.split()[0]
                if tool.startswith("./"):
                    with self.subTest(command):
                        found = Path(gates.program(area, tool))
                        self.assertTrue(found.is_file() and found.parent == ROOT / folder, found)

    def test_a_tool_that_is_missing_is_the_builds_and_one_that_fails_is_not(self):
        with mock.patch.dict(gates.AREAS, {"x": ([], ".", None, [])}):
            self.assertTrue(gates.run("x", "no-such-tool-anywhere"))
            self.assertFalse(gates.run("x", "python -c exit(1)"))
            with mock.patch.object(gates.subprocess, "run", side_effect=PermissionError):
                self.assertRaises(PermissionError, gates.run, "x", "python -c 0")

    def test_only_one_script_starts_git(self):
        for file in (ROOT / "scripts").glob("*.py"):
            if file.name != "git_cmd.py":
                self.assertNotIn('["git"', file.read_text("utf-8"), file.name)


if __name__ == "__main__":
    unittest.main()
