"""The briefs carry the slots and nothing about the axis; the report path follows the overlay."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import review_briefs  # noqa: E402
import reviews  # noqa: E402


class ReportDirTest(unittest.TestCase):
    def test_claude_prefix_is_dropped_and_other_prefixes_kept(self):
        self.assertEqual(reviews.report_dir("claude/web-invites-55"), "docs/reviews/web-invites-55")
        self.assertEqual(reviews.report_dir("retro/2026-09-14"), "docs/reviews/retro/2026-09-14")


def _brief(what="P.", known="", base="main", sha="abc1234def56", since=None):
    return review_briefs.brief("claude/x", 7, "C:/wt/x", what, known, base, sha, since=since)


class BriefTest(unittest.TestCase):
    def test_every_slot_is_filled_and_no_axis_is_named(self):
        text = _brief(what="One paragraph.\n", known="CI green.\n")
        self.assertIn("`claude/x` (PR #7)", text)
        self.assertIn("`C:/wt/x`", text)
        self.assertIn("One paragraph.", text)
        self.assertIn("CI green.", text)
        self.assertIn("`docs/reviews/x/pr-review.md`", text)
        # the slots are the diff's; nothing in the frame names what the reviewer looks for
        for axis in ("correctness", "direction", "architecture", "weight"):
            self.assertNotIn(axis, text)

    def test_the_repository_named_is_the_one_gh_json_asks(self):
        # The template named the project these scripts were copied from until 2026-10-06.
        self.assertIn("(PR #7) of `Atomtomate/constellate`.", _brief())

    def test_known_defaults_when_empty(self):
        self.assertIn("Nothing beyond the paragraph above.", _brief())

    def test_the_diff_is_against_the_base_given(self):
        stacked = _brief(base="claude/base-1")
        self.assertIn("`git diff origin/claude/base-1...HEAD`", stacked)
        self.assertNotIn("origin/main", stacked)

    def test_the_head_and_the_cap_reach_the_brief(self):
        """The sha names the commit the report opens with; the cap is `reviews.py`'s number,
        so the brief and `check_docs.py` cannot disagree about it."""
        text = _brief()
        self.assertIn("at `abc1234def56`", text)
        self.assertIn("`Reviewed at abc1234def56`", text)
        self.assertIn(f"its cap of {reviews.REPORT_CAP} lines", text)

    def test_a_verification_claim_is_the_branchs_account_not_a_fact(self):
        text = _brief(known="Each mutation fails exactly one test.")
        self.assertIn("the branch's own account", text)
        self.assertNotIn("not re-derived", text)

    def test_a_second_pass_reads_the_fixes_range_alone(self):
        text = _brief(since="abc1234")
        self.assertIn("`git diff abc1234...HEAD`", text)
        self.assertNotIn("origin/main...HEAD", text)
        self.assertIn("`docs/reviews/x/pr-review-first-pass.md`", text)


class MainTest(unittest.TestCase):
    """The CLI reads the base off the PR, takes --base instead, and aborts with neither.

    Wired through `main` on purpose: the first version tested `brief()` alone, and dropping
    the argument from the call in `main` left every test green while every brief named the
    wrong base (the tech review of PR #214).
    """

    def _run(self, *extra: str, base_from_gh: str | None) -> tuple[int, str]:
        with tempfile.TemporaryDirectory() as tmp:
            what = Path(tmp) / "what.md"
            what.write_text("P.\n", encoding="utf-8")
            out = Path(tmp) / "briefs"
            argv = [
                "--branch", "claude/x", "--pr", "7", "--worktree", "C:/wt/x",
                "--what", str(what), "--out", str(out), *extra,
            ]
            with mock.patch.object(review_briefs.gh_json, "pr_base", return_value=base_from_gh):
                code = review_briefs.main(argv)  # the abort case prints its one line; that is fine
            written = out / "pr-review.md"
            return code, written.read_text(encoding="utf-8") if written.is_file() else ""

    def test_base_comes_from_the_pr(self):
        code, text = self._run(base_from_gh="claude/base-1")
        self.assertEqual(code, 0)
        self.assertIn("`git diff origin/claude/base-1...HEAD`", text)

    def test_base_flag_overrides_gh(self):
        code, text = self._run("--base", "claude/base-2", base_from_gh="claude/base-1")
        self.assertEqual(code, 0)
        self.assertIn("`git diff origin/claude/base-2...HEAD`", text)

    def test_no_base_from_anywhere_aborts(self):
        code, text = self._run(base_from_gh=None)
        self.assertEqual(code, 1)
        self.assertEqual(text, "")


class RemedyOrderTest(unittest.TestCase):
    """The brief carries the owner's remedy order, strongest first (#169).

    Spelled out here rather than imported from the module, so emptying the paragraph fails
    this instead of passing it. The order is the rule -- prose last, and only with a reason
    -- so the assertion is on the positions, not on four separate substrings.
    """

    REMEDIES = (
        "code that makes the mistake impossible",
        "a test that fails when the invariant breaks",
        "a check under `scripts/` with a countable answer",
        "then prose",
    )

    def test_the_brief_carries_it_in_order(self):
        text = _brief()
        found = [text.find(remedy) for remedy in self.REMEDIES]
        self.assertNotIn(-1, found, "the brief has lost part of the remedy order")
        self.assertEqual(found, sorted(found), "the brief has it out of order")

    def test_prose_is_the_last_resort_and_has_to_say_why(self):
        self.assertIn("only when none of the three can express it, saying which and why", _brief())


if __name__ == "__main__":
    unittest.main()
