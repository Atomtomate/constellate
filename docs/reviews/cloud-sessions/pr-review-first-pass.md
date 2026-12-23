Reviewed at `7eded225e155`.

**Verdict:** not ready — the setup works in CI, but CI cannot report a failed part of it, a reopened session on a rebuilt machine gets no setup, and the owner's instructions leave out the one condition the start hook depends on.

**Decisions:**
- Build sessions may run on cloud machines; data, ready, merging and the boards stay on the PC: recorded, `infra/README.md`.
- The fleet's address is relative to this repository's own: recorded, `infra/README.md`.
- No session link in commits or pull requests (`attribution.sessionUrl`): silent in the repository, stated in the PR body for the owner.
- Python 3.13 on a cloud machine comes from `uv`, through a small script in `/usr/local/bin`: recorded, `infra/cloud-setup.sh`.

**Measured:** 133 lines added against 200. No suite touched; none run here. All five CI jobs passed at
`7eded22`; the new `cloud` job took 37 s.

### 1. correctness · medium · `.github/workflows/infra.yml:71` — the check that no part of the setup script failed can never fail, and neither can the one on line 69
Proof: `bash -e` ignores a failing command that starts with `!`. A copy of the step with "postgres_17: FAILED" in the log printed that line, went on and ended 0. So a failed `plain_python` or `checkout` passes, and so does a runner that already has `python3.13`, where the install is never tried.
Fix: `if grep FAILED /var/log/constellate-setup.log; then exit 1; fi` (tried: ends 1), and the same form for line 69.

### 2. direction · medium · `infra/README.md:36` — the owner is not told that a session must have this repository alone and must not be a project's thread
Proof: the official page "Cloud environments" says a session with several repositories, or a thread in a project, runs no hook from `.claude/settings.json`. Then there is no `ready.py`, no list of differences and no stop hook. Adding the fleet's repository to the session is the obvious answer to "fleet: FAILED", and it causes exactly this.
Fix: one sentence in "The environment": start each session with this repository only, outside a project, and never add the fleet's to it. Prose, because the choice is made on claude.ai, and no code of ours runs once it is wrong.

### 3. correctness · medium · `.claude/settings.json:8` — a session reopened after its machine was taken away is not made ready, though `infra/README.md:42` says "In every session"
Proof: the matcher is `startup|clear`. The official pages say a reopened session keeps its conversation on a fresh machine, and that a resumed session starts the hook as `resume`; their own install example uses `startup|resume`. The new clone then has no API environment or web packages from the hook, and its git hooks are off, so commits and pushes skip the gates without a word. Not tried on a real machine.
Fix: `startup|resume|clear`; a repeat of `ready.py` takes seconds. On the PC a resumed session then prints the digest again; if that is unwanted, `main` reads `source` from the event and stops after the cloud part.

### 4. correctness · medium · `.github/workflows/infra.yml:14` — a change to the start hook does not start the only job that runs its cloud part
Proof: `gates.areas_for(["scripts/hook_session_start.py"])` gives `record` alone, and no test under `scripts/tests/` names this hook or `CLAUDE_CODE_REMOTE`. A later edit that breaks the cloud part merges green.
Fix: add `scripts/hook_session_start.py` to both `paths:` lists and to the `infra` area in `scripts/gates.py`; `test_gates.py` holds them together.

### 5. correctness · low · `infra/cloud-setup.sh:31` — when Docker is down, the image is asked for before Docker answers
Proof: without systemd, `service docker start` runs Docker's init script, which starts the daemon with `start-stop-daemon --background` and returns at once; `docker pull` follows immediately. The part then fails, the saved machine lacks the image, and each session downloads it again. CI's Docker is already up, so this path has never run. Read in the init script, not run.
Fix: between the two lines, `timeout 30 sh -c 'until docker info > /dev/null 2>&1; do sleep 1; done'`.

### 6. direction · low · `scripts/gates.py:230` — a green push of `cloud-setup.sh` does not say that only CI runs it
Proof: `Area.ci_only` is for "what this area's workflow runs that has no local counterpart at all"; for this file `not_run_here` returns an empty string. `infra/README.md:15` still says the area checks `compose.yaml` and `ready.py`.
Fix: `ci_only="the cloud setup script and the start hook on Ubuntu (CI-only)"` on the `infra` area, and the script's name in that README sentence.

### 7. direction · low · `.githooks/pre-commit:13` — the hook cites an instruction the root `CLAUDE.md` no longer gives
Proof: it says "Set relatively, as the root CLAUDE.md asks"; this branch replaced that command with `python infra/ready.py`. Line 8, `pre-push:16` and `post-checkout:12` still give the old command as the way to switch the hooks on.
Fix: the three headers name `python infra/ready.py`, and the clause in brackets says that it sets the path relatively.

**Ledger:** `+ Check that cannot fail — a CI or shell assertion whose failing result the shell ignores, such as a leading "!" under "bash -e" — .github/workflows/infra.yml:71`

**Follow-ups:**
- `scripts/tests/test_hooks.py:59` and `:91` define `ReportsInFlightTest` twice; the second replaces the first, so the first never runs. Delete the first.
