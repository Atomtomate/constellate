"""The two checks, each on a small tree with one fault of every kind they know."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import check_docs  # noqa: E402
import gates  # noqa: E402

GOOD = {
    "docs/adr/README.md": "## Accepted\n[1](0001-a.md)\n",
    "docs/adr/0001-a.md": "# One\n- **Status:** Accepted\n",
    "a.md": "# Top\n[here](#top) [there](docs/adr/0001-a.md#one) ADR-0001 `ADR-0009` [w](https://x.y)\n",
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

    def test_an_adr_listed_under_another_status_is_named(self):
        index = {"docs/adr/README.md": "## Parked\n[1](0001-a.md)\n"}
        self.assertIn("ADR-0001 is Accepted", "".join(self.problems(**index)))


class Gates(unittest.TestCase):
    def folders(self, *paths, staged=False):
        return {folder for folder, _ in gates.due(list(paths), staged)}

    def test_a_change_runs_its_own_area_only(self):
        self.assertEqual(self.folders("api/src/x.py"), {"api"})
        self.assertEqual(self.folders("docs/a.md"), {"."})
        self.assertEqual(self.folders("api/openapi.json"), {"api", "web"})

    def test_a_commit_runs_only_the_fast_checks(self):
        self.assertEqual(self.folders("web/src/x.ts", staged=True), set())


if __name__ == "__main__":
    unittest.main()
