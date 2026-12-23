"""Do the documents still point at what exists? Links and headings, ADR numbers and statuses, and
the letters of the open questions.

Standard library only: it runs in a hook, on any Python, before anything is installed.
"""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LINK = re.compile(r"(?<!!)\[[^\]]*\]\(<?([^)>\s]+)>?\)")
FENCE = re.compile(r"^(```|~~~).*?^\1", re.M | re.S)
FLEET = ".claude/agents"


def prose(path: Path) -> str:
    """The file without its code, where a bracket is no link."""
    text = FENCE.sub("", path.read_text(encoding="utf-8"))
    return re.sub(r"`[^`\n]*`", "", text)


def anchors(path: Path) -> set[str]:
    """The ids GitHub gives the file's headings."""
    found: dict[str, int] = {}
    for title in re.findall(r"^#+ (.+?)\s*#*$", FENCE.sub("", path.read_text("utf-8")), re.M):
        plain = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", title).lower()
        slug = re.sub(r"[^\w\- ]", "", plain).strip().replace(" ", "-")
        n = found[slug] = found.get(slug, -1) + 1
        if n:
            found[f"{slug}-{n}"] = 0
    return set(found)


def broken_links(root: Path, file: Path) -> list[str]:
    """The relative links of one file that lead nowhere.

    A link into the fleet is let through while the fleet is not checked out, as in the build.
    """
    out = []
    no_fleet = not (root / FLEET / "CLAUDE.md").exists()
    for target in LINK.findall(prose(file)):
        if re.match(r"[a-z]+:", target):
            continue
        name, _, anchor = target.partition("#")
        to = (file.parent / name).resolve() if name else file
        if no_fleet and to.is_relative_to(root / FLEET):
            continue
        if not to.exists():
            out.append(f"no such file: {target}")
        elif anchor and to.suffix == ".md" and anchor not in anchors(to):
            out.append(f"no such heading: {target}")
    return out


def check(root: Path, files: list[Path]) -> list[str]:
    """One line per thing that does not hold."""
    out = []
    adrs = {p.name[:4]: p for p in (root / "docs/adr").glob("[0-9]*.md") if p.name[:4] != "0000"}
    for file in files:
        where = file.relative_to(root).as_posix()
        out += [f"{where}: {problem}" for problem in broken_links(root, file)]
        for number in sorted(set(re.findall(r"\bADR-(\d{4})\b", prose(file))) - {*adrs, "0000"}):
            out.append(f"{where}: ADR-{number} does not exist")
    listed, section = {}, ""
    for line in (root / "docs/adr/README.md").read_text("utf-8").splitlines():
        if line.startswith("## "):
            section = line[3:].strip()
        elif row := re.match(r"\| *\[(\d{4})\]", line):
            listed[row[1]] = section
    for number, file in sorted(adrs.items()):
        status = re.search(r"^- \*\*Status:\*\* (\w+)", file.read_text("utf-8"), re.M)
        if not status or listed.get(number) != status[1]:
            said = status[1] if status else "without a status"
            out.append(f"docs/adr/README.md: ADR-{number} is {said}, listed: {listed.get(number)}")
    questions = root / "docs/08-open-questions.md"
    letters = re.findall(r"^(?:### |\*\*)(Q-[A-Z]+)\b", questions.read_text("utf-8"), re.M)
    for letter in sorted({q for q in letters if letters.count(q) > 1}):
        out.append(f"docs/08-open-questions.md: {letter} is there twice; old texts cite it")
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    found = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "*.md"],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True,
    )
    files = [ROOT / name for name in found.stdout.splitlines() if (ROOT / name).is_file()]
    problems = check(ROOT, files)
    print("\n".join(problems) or "documents: every link, heading and ADR exists")
    sys.exit(bool(problems))
