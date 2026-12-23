"""Do the documents still point at what exists? Links and anchors, ADR numbers, each ADR's status.

Standard library only: it runs in a hook, on any Python, before anything is installed.
"""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LINK = re.compile(r"(?<!!)\[[^\]]*\]\(<?([^)>\s]+)>?\)")
FENCE = re.compile(r"^(```|~~~).*?^\1", re.M | re.S)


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


def check(root: Path, files: list[Path]) -> list[str]:
    """One line per thing that does not hold."""
    out = []
    adrs = {p.name[:4]: p for p in (root / "docs/adr").glob("0*[1-9]-*.md")}
    for file in files:
        where, text = file.relative_to(root).as_posix(), prose(file)
        for target in LINK.findall(text):
            if re.match(r"[a-z]+:", target):
                continue
            name, _, anchor = target.partition("#")
            to = (file.parent / name).resolve() if name else file
            if not to.exists():
                out.append(f"{where}: no such file: {target}")
            elif anchor and to.suffix == ".md" and anchor not in anchors(to):
                out.append(f"{where}: no such heading: {target}")
        for number in set(re.findall(r"\bADR-(\d{4})\b", text)) - set(adrs):
            out.append(f"{where}: ADR-{number} does not exist")
    index = (root / "docs/adr/README.md").read_text("utf-8") if adrs else ""
    for number, file in adrs.items():
        status = re.search(r"Status:?\**:?\s*\**\s*(\w+)", file.read_text("utf-8"))
        above = re.findall(r"^## (\w+)", index.partition(file.name)[0], re.M)
        if not status or above[-1:] != [status[1]]:
            out.append(f"docs/adr/README.md: ADR-{number} is {status and status[1]}, not so here")
    return out


if __name__ == "__main__":
    listed = subprocess.run(
        ["git", "ls-files", "*.md"], cwd=ROOT, capture_output=True, text=True, check=True
    )
    problems = check(ROOT, [ROOT / f for f in listed.stdout.splitlines() if (ROOT / f).is_file()])
    print("\n".join(problems) or "documents: every link, heading and ADR exists")
    sys.exit(bool(problems))
