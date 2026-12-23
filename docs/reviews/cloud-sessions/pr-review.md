Reviewed at `4d2c50a502c1`.

**Verdict:** not ready — on a cloud machine the setup command's own tests fail, which blocks commits there, and the new hook is not found when a session is compacted while it works in `api/` or `web/`.

**Decisions:**
- No setup script; a start hook of its own does everything on a cloud machine: recorded, `infra/README.md` and the commit.
- `uv` supplies the API's Python where it is missing: recorded, `infra/ready.py`.
- The environment has full network access, where the first version asked for `Limited`: recorded in the commit and in the handoff, which is not committed yet; `infra/README.md` no longer names a level.
- Session links stay in commits: recorded in the commit; the PR body still tells the owner the opposite.

**Measured:** 105 lines added on top of #61 against 200, reports aside. `infra/tests` 1.0 s here, the `cloud` job 22 s,
the hook on the PC 0.3 s. At this head only the Infra workflow ran, started by hand: the PR conflicted with `main`.
The merge `5184d1b`, made during this pass and not pushed, has the same files as this head and drops nothing of #61.

### 1. correctness · medium · `infra/tests/test_ready.py:51` — on a machine with `uv` and without Python 3.13, a test of the setup command fails
Proof: the test looks for "3.13 -m venv", and `ready.py:83` now gives "3.13 python -m venv". Run with a stand-in for such a machine: 1 of 5 install tests fails. `.githooks/pre-commit` runs these tests, so a cloud session cannot commit a change under `infra/`, to `compose.yaml` or to a workflow. CI misses it, because its `infra` job installs 3.13 first.
Fix: `assertRegex(self.ran[0], r"3\.13( python)? -m venv")` (matches all three forms), and `python -m unittest discover infra/tests` as a step of the `cloud` job, which is such a machine.

### 2. correctness · medium · `.claude/settings.json:8` — after a compaction in `api/` or `web/` the hook does not start, and the note it exists to repeat is gone
Proof: the hooks page says "Handlers run in the current directory"; a `cd` in the main session lasts, and `api/CLAUDE.md` says to run everything from `api/`. From there the command ends 2, "can't open file ...\api\infra\cloud_start.py". Compacting is the case the hook's docstring names. On the PC the same start shows a hook error. Tried from a shell, not in a live session.
Fix: `python "${CLAUDE_PROJECT_DIR}/infra/cloud_start.py"`, the form the hooks page gives for this; `ready.py` already finds its root by its own path.

### 3. correctness · low · `infra/cloud_start.py:33` — an install that takes over 180 s takes the note with it, a guard the first version had
Proof: the hooks page says a hook that times out is cancelled and its output discarded, so printing the note first does not save it. At `7eded22` the call had `timeout=150` inside the hook's 180. Now a hanging registry leaves the session without "Push after every commit" and without the name of the part that hung, against the docstring's "a part that failed says so in its line".
Fix: `timeout=150` on the call, and one printed line on `subprocess.TimeoutExpired`.

### 4. direction · low · `infra/README.md:27` — it still says Python 3.13 "has to be installed", and `infra/ready.py:8` that the command changes "nothing outside this repository"
Proof: `_interpreter` now lets `uv` fetch 3.13; in the CI log it lies in `/home/runner/.local/share/uv/python/`. Both sentences are false on Linux with `uv`.
Fix: "which has to be installed, unless `uv` is there to fetch it", and the same exception in the docstring. Prose, because no check can compare a sentence with what a command does.

**Ledger:** `+ Hook path that depends on the directory — a hook command with a relative path, which fails once the session has changed directory — .claude/settings.json:8`

**Follow-ups:**
- `.claude/settings.json`: the stop hook has the same relative path; from `api/` it ends 2, which on that event blocks the stop with "can't open file". `${CLAUDE_PROJECT_DIR}` alone is not enough there: it stays on the first checkout when a session enters a worktree, and `hook_stop.py` judges the checkout it lies in.

**After this pass, by the session.** All four findings are fixed as proposed, and the follow-up is
done as well: the stop hook and the digest hook first go to the root of the checkout they are started
in, tried from the root, `api/` and `web/`. Two lines of the note changed on what a real cloud
machine showed (Docker's start, attaching the fleet). No third pass: apart from those texts each
change is one line that this report names or that was run.
