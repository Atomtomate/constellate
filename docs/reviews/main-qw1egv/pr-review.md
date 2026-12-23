Reviewed at `5dbd06c66c73`.

**Verdict:** not ready — two sentences in the instruction files are untrue, and the fleet's new rule about the desk arrives without the line that switches it on; each is a fix of one sentence.

**Decisions:**
- The instruction files describe the collection: the owner's, recorded.
- What an entry holds (details per kind, extra ones, hiding instead of deleting): the owner's, recorded in the roadmap only (finding 4).
- The first entries are those the owner already follows: in the roadmap, not marked as the owner's or the coordinator's (finding 5).
- The checklist drops the deletion of live records and the Web API's and Last.fm's terms: covered by ADR-0003's revision of 2026-12-23.

**Measured:** +68 / -64, prose and one submodule pointer; no estimate, and the PR says so. No suite touched. `python3 scripts/check_docs.py` and `scripts/check_layering.py` pass; CI's `record` and `api` are green. Prose only: no correctness and no code architecture to review.

### 1. direction · medium · `api/src/constellate/CLAUDE.md:26` — "whoever stores or logs one passes it through `shown_error`" is false for both importers, the only log adapters there are
Proof: `services/ingest.py:114` stores `f"{type(error).__name__}: {error}"`; only `poll.py` and `services/enrich.py` call `shown_error`. I ran `ingest` on a broken Spotify file: the run keeps "JSONDecodeError: Expecting value: line 1 column 9 (char 8)", where `shown_error` gives "JSONDecodeError (text withheld)". `GET /sources` shows that text.
Fix: here, "`poll.py` and `services/enrich.py` pass it through `shown_error`; `ingest` stores an importer's error with its text". The stronger remedy is code, for a later PR: `ingest` calls `shown_error` itself, with a test (Follow-ups).

### 2. direction · medium · `CLAUDE.md:6` — "read only to choose from" shuts out the patterns, which the owner decided they want
Proof: `docs/00-vision-and-scope.md:26`, one of the owner's four decisions: "Patterns in the full history are wanted too, and come second to the collection"; line 47 repeats it. The text in #68's body has no "only", so the PR body's "with 'read' for 'imported'" is not the whole change. `README.md:10` has the same sentence.
Fix: in both files, "are read to choose from, and later for patterns; nothing records what is played". Prose: no script can compare a summary with a decision.

### 3. direction · medium · `.claude/agents.local.md:103` — the pointer brings the rule that the owner's decisions go to the desk "where `agents.local.md` names one", and the overlay names none
Proof: fleet `CLAUDE.md` at `feb2849`, and `desk/desk.md`: "The project's `agents.local.md` then says where the desk is"; the template puts it under the project's docs and record. `docs/digests/2026-12-23.md:86` treats this project's desk as running ("the one queue"). Unnamed, the rule binds no session here, and each keeps asking the owner in its own chat.
Fix: one line in "Project docs and record" naming the desk's session, and where its page is if that link may stand in this repository. If the desk is not to be used here yet, say that in the PR.

### 4. direction · low · `docs/07-roadmap.md:96` — the only record of the owner's decision on an entry can be read two ways, and the model's page does not know it
Proof: "details of its own, which they change on the website" reads as editing what is written; the end of the sentence shows that the set of fields is meant. The two lead to different first tables. `docs/02-domain-model.md:15` calls §5 "what comes next", and §5 still has a fixed rating and a fixed note, with no pointer to the decision; Q-I does not mention it either.
Fix: "each kind of entry has its own set of fields, which the owner adds to and takes from on the website"; one clause in the note under §5's heading pointing to M2. Prose until the table exists; then a test that hiding a field and putting it back keeps its text.

### 5. direction · low · `docs/07-roadmap.md:87` — M2 begins with those the owner already follows, and no document says how that list gets in
Proof: line 92 has two ways in, one share at a time or a list made from the history files, which hold plays and watches. Neither `docs/01` document mentions followed artists or subscribed channels, and Q-H asks only for title and creator. The handoff also drops its question whether the owner keeps favourites somewhere already, without an answer.
Fix: one clause at line 92: whether the services hand out a list of whom the owner follows is to be looked up before the plan. Say whose choice the starting point is, and put the answer or the question back in the handoff.

### 6. direction · low · `.claude/agents.local.md:170` — the shortened rule on observations cites the section that owned the part just removed
Proof: the two reasons that remain are in ADR-0003's Decision (line 85); its Consequences (line 124) hold the replacing of live plays, which this change takes out.
Fix: "(ADR-0003, its Decision; `docs/02-domain-model.md` §4)".

**Ledger:**
`seen Rule told at several sites — api/src/constellate/CLAUDE.md:30` (what `poll.py` does without and with a name is its docstring's, lines 11 to 13, and `api/CLAUDE.md:20`'s; #56's text ended by pointing there)
`seen Rule told at several sites — CLAUDE.md:3` (the paragraph is `README.md:8` almost word for word, so finding 2 stands in both)

**Follow-ups**
- `ingest` words every failure itself, through `shown_error`, and `poll.py`'s `_Guarded` no longer has to; the file adapters' own refusals then become plain `RuntimeError`s, or "the file is not a JSON array" is withheld too.
