Reviewed at `f9da1bfd8e23`.

**Verdict:** not ready — the scripts are sound, but the new rules leave two ordinary cases with no permitted way through the gates, and the root's replacement text carries a wrong count.

**Decisions:**
- One reviewer, one report, an 80-line cap: recorded (fleet manual, overlay, PR title).
- The old reviewers' reports stop being read as reviewer reports: silent (finding 4).
- Small and large modes, one session per PR: recorded in the overlay, from the fleet's template.
- A briefed lane files an owner question instead of asking: recorded, against the overlay's own `## Modes` (finding 5).

**Measured:** scripts and tests +203/-309 against at most +120 net; prose, overlay and README, +33/-34. Scripts suite, 361 tests: 3.1 s in CI (2.3 s on `main`); 41, 49 and 54 s here on a loaded machine, so the PR's 15 s was not reproduced locally and the CI figure is the one to quote against the 25 s budget.

### 1. Direction · medium · `scripts/hook_stop.py:88`, `scripts/check_prs.py:176` — a trivial commit after the report is stale, and no permitted step clears it
Proof: in a scratch repo, code, then fold plus report, then a one-line lint commit: `pass_state` returns `stale` and the hook blocks. The manual allows a second pass only for a non-trivial fix, and both messages say to commit the report after the fix, which git cannot do with an unchanged file. A CI lint fix or a merge of `main` hits this on any PR. The old text's remedy, a second wave, always applied.
Fix: name the second exit in both messages and test it: a line in the report naming those commits and why they earn no pass, which moves `pass_state`'s baseline. The root's "until the pass covers it" then says the same two exits.

### 2. Direction · medium · `.claude/agents.local.md:147` — large mode requires a plan review that the brief script cannot brief and whose report has no name
Proof: line 134 says `review_briefs.py`'s output, "never freehand"; that script requires `--pr` and only ever briefs a diff. Written to the one path the overlay gives, `pr-review.md`, a plan review makes `close_report.waits_on` print "pass folded, still a draft" for unreviewed code. Named `pr-review-plan.md`, as `m1-plan` did, it matches `is_reviewer_report`'s prefix: uncommitted, it made `reports_in_flight` true and silenced the hook on a stale branch (both run), the plan-as-pass failure that function's docstring cites from PR #285.
Fix: a `--plan FILE` form of the brief that writes to `pr-review-plan.md`; `is_reviewer_report` matches exactly `pr-review` and `pr-review-first-pass`; one test that a plan review is not a pass in flight.

### 3. Direction · medium · PR body, "Root CLAUDE.md" item 2 — the replacement leaves "The other eight are reachable" in the root, and five remain
Proof: the fleet at `e1495f8` has nine definitions; less the four entry points, that is the three specialists, `qa` and `pr-review`. The `docs/reviews/` row of the root's table ("one report per reviewer", line 118) is also left out of the text.
Fix: item 2 drops the number ("The others are reachable"), so no roster change breaks it again; add the table row, pointing at `docs/CLAUDE.md`'s.

### 4. Direction · low · `scripts/failure_ledger.py:385` — fifteen reports no digest has read vanish from the ledger, and nothing in the PR says so
Proof: `failure_ledger.py --since docs/digests/2026-10-11.md` prints "Review reports since (15)" on `main` and "(0)" here. The brief calls it deliberate; the PR body and all three commit messages are silent, and the `manager` reads that ledger first.
Fix: one line in the PR body and the handoff telling the next `manager` to run the ledger from `b57d4db` for that period. Prose, because code for it would be the compatibility path the caller ruled out.

### 5. Direction · low · `.claude/agents.local.md:149` — the overlay gives a briefed lane two opposite instructions, and a second modes table away from `## Modes`
Proof: line 25 makes attended the default, where an owner's question "is asked, with a leaning, and the turn waits"; line 149 says a briefed lane files it as an issue. The manual sends a reader to the overlay's "Modes" table for small, large and unattended, and that heading holds no small or large.
Fix: delete the sentence, since the root's merge rule and the unattended row own it, and move the small/large table under `## Modes`. Prose, because no script reads either.

### 6. Correctness · low · `scripts/review_briefs.py:80` — a second pass's brief relies on the first report without naming it
Proof: rendered with `since` and an empty `known`, the brief says "what the first report settled is not re-derived" and contains no path to that report; the text it replaced said the reports were "named below by path". The reviewer starts cold and cannot tell whether a fix undid a finding.
Fix: format the derived path, `pr-review-first-pass.md` in `report_dir(branch)`, into `WHERE_SINCE`, and assert it in `test_a_second_pass_reads_the_fixes_range_alone`.

### 7. Weight · low · PR body, "Root CLAUDE.md" items 1 and 3 — the weight-blocks and measured-numbers rules are written twice in one file
Proof: item 1 adds "weight findings included" and the **Measured** section; item 3 repeats both in "A weight finding blocks like a defect; … the PR body the measured numbers", which the fleet manual's budgets paragraph also owns.
Fix: cut that sentence from item 3; about two lines from a file every session loads.

**Ledger:** `seen Rule told at several sites — PR #40 body, "Root CLAUDE.md" items 1 and 3`

**Follow-ups:**
- `scripts/check_prs.py:10` says branch protection "is not configured"; the root says `main` is protected since 2026-11-03. Stale before this branch.

**What carried it:** running `pass_state` and `reports_in_flight` on a scratch repository, which turned findings 1 and 2 from a reading of the rules into reproduced states.

**After the pass:** `4c8bcaf` applies the root and `docs/CLAUDE.md` text this report read in the PR body, with finding 7's cut (the coordinator, for the owner's fleet request of 2026-12-15). Instruction prose, no logic: it earns no pass. Nor does the handoff committed with this line.
