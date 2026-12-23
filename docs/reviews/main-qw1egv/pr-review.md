Reviewed at `c1f5fe83e172`.

**Verdict:** not ready — the roadmap drops the totals split the owner chose by name on a reason that is not so, and ADR-0002 and `docs/03` still make the poller and the extension part of the design.

**Decisions:**
- Constellate gathers what the owner chooses and records nothing; the two history files stay to choose from: the owner's, recorded.
- Last.fm, the poller, the daily capture and the extension dropped by name: the coordinator's reading, in places written as the owner's (finding 3).
- The YouTube Music split and private-session filter (#29) dropped: reverses an owner's answer, not said (finding 1).
- No app registered with Spotify: recorded; `docs/ideas/companion-app.md` dates it as the owner's.
- YouTube lengths, built in #57: neither kept nor dropped (finding 4).
- M2 may start while M1 is open: silent (finding 6).
- The totals "stay as they are" (`docs/00:63`): settles without saying so what a YouTube total may add up, which today's digest (recommendation 1) leaves to the owner.
- Q-E open again as a whole: recorded, without saying that the owner offered a server and the coordinator reopened the question.

**Measured:** +144 / -115, all prose; no estimate stated (finding 11). No suite touched. `python scripts/check_docs.py` passes. Prose only, so there is no correctness and no code architecture to review.

### 1. direction · high · `docs/07-roadmap.md:62` — the totals split is dropped as something that "waited behind" the live sources, but it needs none of them and the owner chose it
Proof: the split reads `header` from the Takeout file and `incognito_mode` from the Spotify export, the two files that stay (`docs/02:54-56`). It waited for the end of M1, by the owner's choice of 2026-11-03: "the YouTube Music split and private-session filtering ship after M1" (`docs/02:638-640`; #29: "this work is committed"). `docs/02` still promises it in four places, and the diff deletes the roadmap's warning that totals count private plays.
Fix: take #29 out of the dropped list, put it back as "after M1" with that warning, and leave the issue open. If the coordinator leans to dropping it, ask the owner. Prose, because no script can tell a reversed answer from an edited one.

### 2. direction · high · `docs/adr/0002-the-stack.md:178` — ADR-0002 and `docs/03`, "the standard a change is held to", still have the poller, its scheduler and the extension, and nothing in the diff or the handoff says so
Proof: ADR-0002's decision is "with the poller as a one-shot command fired by the OS scheduler" (also `:187-194`, `:222-231`). `docs/03:11-47` draws the poller and the extension as moving parts, and `:25` says "Q-E has placed the store and the poller", against `docs/08:19` "Open again as a whole". `docs/08:103` argues "No ADR" from ADR-0003 alone. `docs/CLAUDE.md` asks for a dated revision note when a decision changes.
Fix: a dated revision in ADR-0002's Consequences (what falls away, why that is safe, that Postgres still has to start with its machine), and `docs/03`'s Shape and "One ingestion path" cut to the API, the store, the importers, the website and whatever finding 4 keeps.

### 3. direction · medium · `docs/00-vision-and-scope.md:73` — the coordinator's reading stands as the owner's word in three documents
Proof: the handoff (`:12-13`) calls the dropped sources and "M2 is next" the coordinator's reading. But `docs/00:73` has "a poller, Last.fm, a daily export, an app, an extension" as "Turned down by the owner"; `docs/07:9` has "the owner put the collection first"; `docs/08:36` signs "each a way to **add**" with "(the owner, 2026-12-23)". `docs/07:62` and `docs/08:101-104` mark nothing, though the PR body says the documents do. Earlier the same day the owner had chosen every live Spotify path offered ("All of these.", `docs/handoffs/2026-12-23-m1-poll-driver.md`), so a reader cannot tell which word is the later one.
Fix: at each place, the owner's sentence first (nothing is recorded; the files stay to choose from), then "the coordinator reads this as …". Q-D also says that it replaces "All of these.". Prose: whose reading it is cannot be computed.

### 4. direction · medium · `docs/07-roadmap.md:49` — nothing says whether YouTube lengths stay, while the daily run that has to delete them loses its place
Proof: #57 put `python -m constellate.enrich` on `main`; it deletes rows over 30 days only when it runs, "once a day" (`enrich.py:3`), as YouTube's terms require (`docs/02` §4). The diff removes lengths from the roadmap, removes Q-E's scheduler "with the daily jobs beside it", and closes #14, which the lengths handoff names for the schedule. `docs/08:27` still reckons with cache rows in a backup, while `docs/08:101` says "the two files only".
Fix: say which. Kept: a line in M1, a daily run in Q-E's list, and #14 retitled instead of closed. Dropped: name it in the dropped list, with `enrich.py` as code to remove. Either way the cache must not be filled from the owner's real file before a daily run exists.

### 5. direction · medium · `docs/adr/0003-the-ingestion-seam.md:172` — the revision says the decision stands, but this diff deletes the reason its simplest alternative lost
Proof: "Deduplicate by key only, and count one stream per service" lost because it "fails 'a day's listening and watching is in the log by the next morning'", linked to `docs/00`'s success criteria (`:212-217`). That criterion is gone, and with two files each service has exactly one stream, which is that alternative. ADR-0002 `:302`, `docs/02:521` and `docs/01-data-sources-spotify.md:322`, `:663` also quote sentences this diff removed from `docs/00`.
Fix: one sentence in the revision on why the split still stands: it is built, and a parser fix is a recompute from `raw`, not a new month-long request. Correct `docs/02:521`, which says the vision's sentence "still holds". Prose: an ADR may rightly quote a document as it then stood, so a check would flag good quotes too.

### 6. direction · medium · `docs/07-roadmap.md:126` — "Ship M1 before starting M2" is gone without a word, and the rule ADR-0002 cites by number is now a different one
Proof: `docs/CLAUDE.md` says a rewritten roadmap includes "what replaced any sequencing rule that was dropped". M1 stays open until about 2027-01-22 (`:47-48`) and M2 is "next", so whether M2 waits is the first thing a lane will ask. ADR-0002 `:193-194` cites "the roadmap's second sequencing rule" for one ingestion path; the second is now "Ask before planning in full", a rule about how sessions work, not an order of milestones. "The same event" has also fallen out of the adapter rule, which the root's constraint keeps.
Fix: say in one line whether M2 starts before the Spotify file arrives, and why. Put the adapter rule back in second place with "the same event and the same item". Move the asking rule to the working agreement, with the text that waits for the owner's yes.

### 7. direction · medium · `docs/07-roadmap.md:77` — `docs/02` §5 does not have the room claimed for an entry with no play
Proof: §5 says only that atlas rows point at an item or a creator. An item without events appears in §6, for websites alone. §1 takes an item's title from the export or Takeout and "never … from a catalogue lookup", and §4 deletes catalogue facts after 30 days. So for a song or video brought in from outside, "Creator and link come with it" (`:78`) has no source the model allows.
Fix: drop the claim, and add the question to `docs/08`: where do title and creator of an entry nobody played come from, typed by the owner or looked up and kept? It decides M2's first table.

### 8. direction · medium · `docs/00-vision-and-scope.md:27` — "the collection" is the first release, a part of it is deferred to M4, and the heading above it says "not building now"
Proof: `:31-34` defines the collection as the things and "the **links between them**"; `:49` makes "the collection" v1; `:71` defers constellations, which are those links. `:91` makes "Who were those creators again?" a v1 criterion, while `docs/07:108` gives that question to M4.
Fix: v1 is the entries with their themes, and the criterion says "by theme"; the links stay in the vision as M4's. Change the heading, since its first item is what gets built next.

### 9. direction · low · `docs/07-roadmap.md:56` — three smaller places where the changed text contradicts itself
Proof: a backup still holds "live plays" here, while `docs/08:27` dropped them from the same sentence. `docs/08:11` says "The store's half is answered" and `:19` "Open again as a whole". `docs/08:35-38` lists a share-sheet target among what is not designed until M5, then gives sharing from the phone's menu to M2.
Fix: delete "and live plays"; make Q-E's first line "was answered on 2026-10-19, open again"; take the share-sheet target out of the M5 list.

### 10. direction · low · `docs/01-data-sources-spotify.md:407` — both source documents still tell the owner to set up what is now dropped
Proof: step 3 registers a Spotify app, step 4 renews its sign-in, step 6 connects Last.fm; the note at `:371` gives the choice of 2026-09-23 as current. `docs/01-data-sources-youtube.md:333` puts the Data Portability spike first. `docs/00:58-60` now sends readers to both.
Fix: one dated line at the head of each: since 2026-12-23 only the file sections apply, see Q-D.

### 11. weight · low · PR body, Measured — no size estimate and no measured lines, on a change that revises an ADR
Proof: the section says "Documentation only. No suite is touched."; the root `CLAUDE.md` asks for lines added beside the plan's budget, and a change to an ADR is past the fleet's tiny bar.
Fix: state +144 / -115 and that no estimate was made.

**Ledger:** `+ Reason deleted, conclusion kept — a document drops a sentence that others quote as their ground — docs/adr/0003-the-ingestion-seam.md:216`

**Follow-ups**
- Code on `main` only a live source uses, under `api/src/constellate/`: `poll.py` (whole; `SOURCES` is empty, `:32`); `domain/streams.py:21-24`, `:29-33`, `:47`; `domain/precedence.py:17-34` (the live ranks); `domain/matching.py:28`, `:78-100`; `services/ingest.py:101-105`, `:209-213`, `:226-230`, `:293-327`, `:374-400`; `repos/observations.py:64-97`; `domain/vocab.py:19` (`to_end`). With the two files left, no pair of streams has a window, so nothing is ever matched, and `MatchWindows.widest` fails on an empty `max()` once its pairs go. #60 edits three of these files, so remove after it.
- The text waiting in the PR body misses `.claude/agents.local.md:48`, which cites the extension's row in `docs/00`'s table that this diff deletes, and the extension and the scheduled task in the root `CLAUDE.md`.
- `docs/ideas/companion-app.md:46` links to this file as the review of that page. Once this report is committed the link shows the wrong review: point it at the earlier version on GitHub.
- `docs/handoffs/2026-12-23-companion-app-plan.md` ("still put the log first") and `2026-12-23-m1-poll-driver.md` (Last.fm "is this lane's next PR") are out of date once this merges: fold both.
