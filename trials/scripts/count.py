"""Hand-written product lines before and after the cut, and what the rest is for."""
import subprocess, re
from collections import Counter
def files(rev): return subprocess.run(["git", "ls-tree", "-r", "--name-only", rev], capture_output=True, text=True, check=True).stdout.splitlines()
def lines(rev, f): return len(subprocess.run(["git", "show", f"{rev}:{f}"], capture_output=True, check=True).stdout.decode("utf-8", "replace").splitlines())
def area(f):
    if f == "web/src/api/schema.d.ts": return None
    if f.startswith("api/src/") and f.endswith(".py"): return "api code"
    if f.startswith("api/tests/") and f.endswith(".py"): return "api tests"
    if f.startswith("api/alembic/") and f.endswith((".py", ".mako")): return "migrations"
    if f.startswith("web/src/") and f.endswith((".ts", ".tsx", ".css")): return "web tests" if ".test." in f else "web code"
def purpose(f):
    f = f.replace("api/src/constellate/", "")
    if re.search(r"auth|sessions\.py", f): return "sign-in"
    if re.search(r"candidate|importers/|sources/(spotify_export|youtube_takeout|records)|domain/(draft|names)", f): return "history files and the list"
    if re.search(r"catalogue|enrich|youtube_data_api|models/cache|services/sources", f): return "video details from YouTube"
    if re.search(r"items|item\.py|creator|vocab", f): return "items and creators"
    return "frame"
tot = {}
for rev in ("HEAD~1", "HEAD"):
    c, p = Counter(), Counter()
    for f in files(rev):
        a = area(f)
        if a: n = lines(rev, f); c[a] += n
        if a == "api code" and rev == "HEAD": p[purpose(f)] += n
    tot[rev] = c; print(rev, dict(c), "sum", sum(c.values()))
print(dict(p))
b, a = tot["HEAD~1"], tot["HEAD"]
for k in b: print(f"{k:11} {b[k]:5} -> {a[k]:5}")
