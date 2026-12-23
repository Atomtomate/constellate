Reviewed at `dcc36c0a4114`.

**Verdict:** not ready — the fix for the hooks made that part fail in every checkout of a clone that has several worktrees and not `extensions.worktreeConfig`; one line repairs it. The other fixes hold, and none undid a finding of the first pass.

**Decisions:**
- `hooks` always writes `.githooks` at the worktree's own level, over any path set there before, the desktop app's included: recorded, its docstring.
- `fleet` moves an older fleet to the recorded commit through `post-checkout`: recorded, its docstring and `infra/README.md`.
- "First run" in `README.md` leaves out the hooks and the fleet: recorded, by the "After cloning" paragraph below it.
- The first pass's finding 4 moves to `claude/cloud-sessions`, where the edits to all three files are staged, and finding 8's check is declined: silent, the PR body says neither yet.

**Measured:** these fixes +68 / -75 without the report, against at most 20 lines more; the branch +349 without it. `infra/tests`, 11 tests: 0.7 to 1.4 s in five runs on the loaded PC, 0.05 s in CI, against 1 s. The PR body still says 356 lines, 12 tests and "none set".

### 1. correctness · medium · `infra/ready.py:84` — the hooks part fails in a clone with several worktrees unless `extensions.worktreeConfig` was turned on by hand
Proof: in a scratch clone with one added worktree and the extension unset, `python infra/ready.py hooks` ended 1 in both checkouts: "fatal: --worktree cannot be used with multiple working trees unless the config extension worktreeConfig is enabled". The version at `17eb2b499064` ended 0 there. This PC's clone has the extension on, CI has one checkout, and the test turns it on itself (`infra/tests/test_ready.py:93`), so none of them shows it; `infra/README.md:25` promises "a new worktree or a new clone" without a condition.
Fix: `_run(["git", "config", "extensions.worktreeConfig", "true"], root)` before line 84 (tried: ended 0, the worktree's hooks are on). `README.md:59`'s "in the clone, once, also" clause then goes.
Test: in the hooks test, unset the extension, run `hooks` again and expect the extension back on.

### 2. correctness · low · `infra/ready.py:111` — after a pull that raises `requires-python`, the API part fails until `api/.venv` is deleted by hand
Proof: with an environment made by 3.13 and the file changed to `>=3.14`, the second run ended 1: "requires a different Python: 3.13.15 not in '>=3.14'". `pip` is there, so the old environment is kept. The first version did the same; the first pass's finding 5 covered new environments only.
Fix: `venv --clear` whenever the digest differs, in place of the `pip` check: fewer lines, but a full install at each change of `api/pyproject.toml` (not tried). Declining is reasonable: it is rare, and the message names the cause.
