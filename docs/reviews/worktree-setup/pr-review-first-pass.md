Reviewed at `17eb2b499064`.

**Verdict:** not ready — three states the command promises to handle end in a permanent failure or a false "switched on" / "already there", and two `CLAUDE.md` files still describe the setup without it.

**Decisions:**
- The setup command lives in `infra/`, not `scripts/`: silent; it fits `scripts/README.md`'s "Report, never fix", but the PR does not say so.
- An install counts as current when a digest of `api/pyproject.toml` or `web/package-lock.json` matches: recorded, `infra/README.md`.
- The `infra` CI job also installs the API and web packages, on changes to `infra/`, `compose.yaml` and workflows only: recorded, the PR body and `infra.yml`.
- `CLAUDE.md` files stay as they are: recorded in the PR body, without who updates them (finding 4).

**Measured:** +356 / -22; the plan gave no estimate (finding 8). `infra/tests`, 12 tests: 2.0 to 3.1 s in four runs here on the loaded PC, 0.08 s in CI, 0.5 s in the PR; no budget. The `infra` CI job took 25 s. API and web suites not re-run.

### 1. correctness · medium · `infra/ready.py:111` — an API environment left half made is never repaired; every later run fails
Proof: `venv` writes `python.exe` first and pip last. I stopped it one second after `python.exe` appeared; two runs of `ready.api` then both failed with `No module named pip`. A `python3.13` without `ensurepip` (Debian without `python3.13-venv`) should leave the same state (not run here).
Fix: decide on the venv's `pip` program instead of its `python`; running `venv` again over a folder without pip repaired it (tried). `test_an_install_that_failed_is_tried_again` covers `web` only: add the `api` case, `python` present and pip absent.

### 2. correctness · medium · `infra/ready.py:88` — hooks can stay off while the command says "switched on", and another repository's hooks count as "already on"
Proof: with `extensions.worktreeConfig` on, a worktree's own config wins over the shared one, and the desktop app writes `core.hooksPath` there. With a path that is gone in it, `hooks` said "switched on" on every run, the path in effect did not change, and the shared config was rewritten, against line 7's "It writes in this checkout only". With another repository's `.githooks` in it: "already on", which `scripts/worktree_status.py:260` reports as a finding.
Fix: accept only this checkout's `.githooks` or the main checkout's (parent of `git rev-parse --git-common-dir`); write with `--worktree` when the value came from `config.worktree` (tried, takes effect); read it back and raise `PartFailedError` if it differs. Add both cases to `HooksTest`, and correct line 7.

### 3. correctness · medium · `infra/ready.py:99` — after a pull that moves the fleet pointer, the old fleet stays and the command says "already there"
Proof: the docstring and `infra/README.md` say to run it again after a pull, and line 97 leaves moving the fleet to `post-checkout`, which a fast-forward pull does not fire. In a scratch clone the pull moved the pointer, `fleet` said "already there", and `git submodule status` still showed `+` and the old commit.
Fix: run the hook that already handles every state, `git -c core.hooksPath=.githooks hook run post-checkout` (tried: it moved the fleet to the recorded commit), then fail if `.claude/agents/CLAUDE.md` is missing, since the hook always exits 0. Add the moved-pointer case.

### 4. direction · medium · `CLAUDE.md:121`, `api/CLAUDE.md:10`, `web/README.md:18` — the files read first for each area do not know the command
Proof: the root table says `infra/` is "Today the development database's bootstrap". `api/CLAUDE.md` still gives `python -m venv .venv` and `pip install`, and `web/README.md` `npm install`. The overlay no longer points to `api/CLAUDE.md` for this, so there are two instructions, and a venv made by hand has no digest file, so the next `ready.py` installs again.
Fix: each names `python infra/ready.py` in place of its own steps, and the root row adds the setup command. If the lane may not edit a `CLAUDE.md`, the PR body carries the text and who applies it. Prose, because no check can tell which instruction is meant.

### 5. correctness · low · `infra/tests/test_ready.py:143` — the test that ties `PYTHON` to `requires-python` does not run on the change that breaks it
Proof: `gates.areas_for(["api/pyproject.toml"])` returns `record` and `api`; neither runs `infra/tests`, and `infra.yml` is not triggered. A raised `requires-python` merges green here, and new environments are still made with 3.13.
Fix: `_interpreter` reads the version from `requires-python` in `api/pyproject.toml` (one `re.search`; `tomllib` needs 3.11). `PYTHON` and `VersionTest` then go.

### 6. direction · low · `README.md:34` — "First run" now ends in a failure for anyone but the owner
Proof: this repository is public; the fleet is private and its URL is `git@github.com:Atomtomate/agents.git`. Without access the `fleet` part fails and the command ends 1. The old "First run" did not touch the fleet.
Fix: `python infra/ready.py api web` there; the "After cloning" paragraph already has the full command. Prose, because the README line is the defect.

### 7. weight · low · `infra/tests/test_ready.py:78` — `HooksTest` creates a git repository for every test
Proof: its three tests took 1.9 of 2.2 s, 2.4 of 2.7 s and 2.0 of 2.0 s in three timed runs. The requirement is one process set-up per module, and findings 2 and 3 add cases here.
Fix: create the repository once in `setUpClass` and unset `core.hooksPath` between tests; saves two `git init` runs now and one per added case.

### 8. weight · low · PR body, Measured — the plan stated neither a size estimate nor a test-time budget
Proof: the overlay's "small" row asks for "a paragraph, with its size estimate and test-time budget"; the table says "none set" for both, so 356 lines cannot be judged against anything.
Fix: have `scripts/check_prs.py` report a ready PR whose Measured section has no budget; it checks nothing about budgets today. For this PR, set both for the fixes before writing them.

**Ledger:** `seen Hand-rolled copy of what exists — infra/ready.py:99` (`post-checkout`) and `infra/ready.py:88` (`hooks_path_finding`); `seen Slow test by construction — infra/tests/test_ready.py:78`; `seen Rule told at several sites — api/CLAUDE.md:10`.

**Follow-ups:** `claude/cloud-sessions` will call this where the private fleet may be out of reach over SSH; its hook has to name the parts it wants or provide access, or every session start ends 1.
