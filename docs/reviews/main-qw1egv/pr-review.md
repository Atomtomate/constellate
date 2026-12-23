Reviewed at `0b7bfb76b34d`.

**Verdict:** not ready — the milestone is ended by the coordinator where the rules give that to the owner, and ADR-0003 still rests on the plays this change decides not to store.

**Decisions:**
- M1 ends without its "Done when"; the owner's real files are not imported: the coordinator's, recorded as such, not put to the owner (finding 1).
- Patterns are read from the files, not from stored plays: recorded in the roadmap, against ADR-0003 (finding 2).
- Whether the collection gets its own tables, and whether the website stays a project of its own, are open again: in the roadmap only (finding 4).
- Backups may be kept longer than five days: silent, against `docs/02` §4 (finding 5).
- Whether the log goes for good is asked once M2 is in use: recorded.

**Measured:** +34 / -25, all prose; the PR body gives no line count (finding 7). No suite touched. `python scripts/check_docs.py` passes. Prose only, so there is no correctness and no code architecture to review.

### 1. direction · high · `docs/07-roadmap.md:75` — M1's "Done when" is deleted and the milestone ended as "the coordinator's decision"
Proof: the fleet manual, "Finishing a task" step 3: a redefined milestone "goes to the owner as a decision, under the handoff's 'Needs a decision' with the two ways to close it, and the roadmap is rewritten once they choose". The four owner decisions at the head of `docs/00` do not include it, the trials' README calls whether the log stays one of "two decisions of the owner", and line 11 calls the same thing a "reading".
Fix: put it to the owner with the leaning (end now, or import both files first) and quote the answer here; if they have already answered, quote that. Prose: no script can tell whose decision a sentence is.

### 2. direction · high · `docs/adr/0003-the-ingestion-seam.md:182` — an Accepted ADR keeps its split for a reason this change removes, and nothing says so
Proof: today's revision says deduplicating by key alone "no longer fails", and that the split stands because it is built and because it keeps every record for a later recompute: "The patterns the owner wants later read those plays." `docs/07:77` now reads patterns from the files and stores no real play. The handoff (`:28`) asks for an ADR-0003 revision for #60 only.
Fix: a dated revision in this PR: only "it is built" still holds, no real record is stored, and whether the split goes is asked with the log. Prose: whether a reason still holds cannot be computed.

### 3. direction · medium · `docs/07-roadmap.md:77` — the main reason for not importing is stated as a fact, but it holds only for one answer to a question left open at line 90
Proof: I reran the trial's `trap.py` on this branch. The first import deletes nothing. After a rename on Spotify, a later import deletes artist and review if the review's key cascades; if it restricts, the import fails and both stay. No such table exists yet, and with tables of its own the collection is not touched.
Fix: "a later import can delete a renamed artist, with what the owner wrote, if the collection hangs on the log's tables". If M2 does choose those tables, a test that imports a rename under an entry should hold it.

### 4. direction · medium · `docs/07-roadmap.md:90` — two decisions that block M2 are opened in the roadmap alone, and both reopen something settled
Proof: the root `CLAUDE.md` says `docs/08` "says what is still open"; neither is there. `docs/02:548` answers the first ("Every atlas table references the log"). ADR-0002 and the standing constraint "TypeScript for the website" answer the second, and the text names neither. A lane briefed from `docs/02` §5 would build on the log's tables.
Fix: one question each in `docs/08`, naming what it reopens, with a leaning; the roadmap points there, and `docs/02` §5 says it waits on the first.

### 5. direction · medium · `docs/08-open-questions.md:27` — the backup limit is loosened here, while the section that owns it still says five days without condition
Proof: `docs/02:532` has "database backups are kept at most five days", and `docs/07:57` repeats it; the overlay says §4 "owns the numbers". The new sentence also gives the export of the log as the long-term copy of the owner's own entries, which that export does not hold, and its "because" now explains the wrong half.
Fix: change the rule in `docs/02` §4 and let `docs/08` and `docs/07` point to it. Say there that entries need a long-term copy of their own.

### 6. direction · medium · `README.md:10` — the documents read first still say the history files are imported
Proof: `README.md:10` "are imported only to choose from"; `docs/00:45` "imported from the files"; `docs/07:43` "in one store, for the owner to choose from". The `CLAUDE.md` text in #68's body, which the handoff (`:30`) sends to the owner for a yes, says "are imported to choose from" too. `docs/07:67` still promises #29, the owner's own choice, as columns promoted from `raw`, which will now hold no real rows.
Fix: correct the three lines and the waiting text before the owner is asked; say at #29 that the split and the filter are then made where the files are read.

### 7. weight · low · PR body, Measured — no lines added are stated, as in the last pass on this branch name (#68, finding 11)
Proof: the section reads "Documentation only. No suite is touched."; the root `CLAUDE.md` asks for the lines added.
Fix: state +34 / -25. `scripts/check_prs.py` could report a Measured section with no line count, since this is the second time.

**Ledger:**
`+ Reason deleted, conclusion kept — a change removes the ground another document gives for a decision and leaves the decision standing on it — docs/adr/0003-the-ingestion-seam.md:182` (also proposed by #68's pass)
`seen Rule told at several sites — docs/08-open-questions.md:27` (the backup limit, in three documents, now two versions)

**Follow-ups**
- This file replaces #68's report, because the branch name is used again. `docs/handoffs/2026-12-23-collection-first.md:18` cites the path for #68's pass: point it at the version at `7a80340`, as `docs/ideas/companion-app.md:47` does for #67.
- If M1 ends, its GitHub milestone still holds #11 to #16 and #45, and its description says "backfilled and ongoing". #15 and #16 are done only when a real file "imports through the one ingestion service"; a check in a throwaway database needs that reworded, by comment.
