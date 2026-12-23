Reviewed at `91b1fcc6d480`.

**Verdict:** not ready — both leanings hold up, but ADR-0005 relies on a link comparison that cannot work for Spotify artists, and the website ADR argues from "no other client" while Q-F and M5 still plan the apps.

**Decisions:**
- The collection gets its own tables, no foreign key to the record; kinds and details are rows: recorded.
- "Nothing merged across services" is read as a rule about the record only: recorded, put to the owner.
- An entry's name is the owner's text (Q-H): recorded, in half a sentence of a table cell.
- A theme becomes a row per entry; §5's constellation, list, dated rating and dated notes go unmentioned: silent (finding 4).
- Pages come from the API program, `web/` is retired with the record's screens, JSON endpoints are written on demand: recorded.
- The website half of ADR-0002's Decision is reversed: silent as to ADR-0002 (finding 2).
- The apps are treated as gone: silent as to Q-F and M5 (finding 3).

**Measured:** +214 / -1, all prose; the PR body says "about 260 lines". No plan or estimate was owed. No suite touched. `python scripts/check_docs.py` passes. Prose only, so there is no code to review for correctness or architecture; I reran the ADRs' storage and import trials, and the results they report hold.

### 1. direction · high · `docs/adr/0005-the-collection-has-its-own-tables.md:67` — "what was picked from the history is recognised by comparing links" is false for Spotify artists, the first thing collected
Proof: Spotify's file names an artist by name only (`docs/02-domain-model.md:402`; `api/src/constellate/sources/spotify_export.py:54` writes `spotify:artist-name`), while a shared link holds an id (`spotify:artist` in the trial's `domain/links.py`). The two never match, so an artist shared from the phone and picked from the list becomes two entries, and the list cannot show them as collected. Line 77 admits this for `@name` channels only.
Fix: let `entry_link` also hold the file's own reference (`spotify:artist-name` and the name), stored when an artist is picked, so its unique key recognises them next time; name the shared-then-picked artist as a second two-entry case. M2's first test: pick an artist, reload the list, see them marked as collected.

### 2. direction · medium · `docs/adr/0006-the-website-comes-from-the-api.md:55` — the list of what changes on acceptance leaves out the Accepted ADR and the standard that this one contradicts
Proof: the PR body says each ADR "names the documents that change then". the website ADR never says ADR-0002 is revised, though `docs/adr/0002-the-stack.md:186` decides "The website is React + Vite + TypeScript in `web/`". It also omits `docs/03-architecture.md:59` ("The contract is the only path to data … No page is rendered with the database one import away"), `docs/03` "One origin" (the website owns every path outside `/api`, held by tests), and Q-J. ADR-0005:82 omits ADR-0003 and `docs/02` §3, which own the merge rule, §6 (a website "is an item with no events"), §8, and the overlay's checklist, which must change "in the same PR" (`.claude/agents.local.md:160`).
Fix: one "On acceptance" list in each ADR naming these, with "Revises ADR-0002" in the website ADR's header. Prose: no script can tell which sentences a decision makes false.

### 3. direction · medium · `docs/adr/0006-the-website-comes-from-the-api.md:74` — React loses because "that door has no one behind it", but the apps are still planned
Proof: Q-F is open and reads a phone app, an extension and a desktop app each "as a way to **add**" (`docs/08-open-questions.md:35`); M5 is "The apps"; `docs/00` keeps "a system of apps". Only recording was dropped. The cost gap leans on the same premise: React's 806 lines include the 184-line JSON router (`routers/entries.py`), unlabelled. Without it the gap is 622 to 431 lines, or 16% in characters instead of 46%.
Fix: say that apps may still come at M5 and what they would then cost (their endpoints, over the same services), label the router in the table, and let pages win on what remains: one program, no Node, no generated client.

### 4. direction · medium · `docs/adr/0005-the-collection-has-its-own-tables.md:41` — `entry_theme` settles an open question silently, and rewriting §5 "to these tables" drops things without saying so
Proof: `docs/02-domain-model.md:735` lists "Theme, constellation and list: one table or three" as open. The ADR gives a theme one line and no id; in the trial its key is its name, so renaming a theme rewrites every entry that has it, which is the ADR's own reason for rejecting "Details keyed by their name". §5's dated rating, several dated notes per target, constellation and recommendation list (M4) have no place in the six tables and no word on where they went.
Fix: make a theme a row with an id, like `detail`, so a rename changes one row; add a sentence each on M4's groups (they point at entries, decided at M4) and on the dates and multiple notes being given up.

### 5. direction · low · `docs/adr/0006-the-website-comes-from-the-api.md:63` — the ADR says two things about the timeline and totals until the record goes
Proof: line 63 keeps `web/` "as it is, unserved"; line 76 calls "pages for the collection, React for the record" "the state until the record goes". If `web/` is unserved, the owner loses the built timeline, totals and sources screens on acceptance, and the question put to them does not say so.
Fix: choose one, and if it is unserved, tell the owner in the question. Prose: it is a statement of intent.

### 6. direction · low · `docs/adr/0005-the-collection-has-its-own-tables.md:73` — finding "everything I rated five" by name breaks the first time a rating is renamed
Proof: rule 1 lets the owner rename a detail for one kind; after "My rating" of bands becomes "Stars", a search by name and type drops every band without a word. M2 promises browsing by rating.
Fix: search by the type `stars`, whatever the name; a test renames one kind's rating and still finds its entries.

### 7. direction · low · `docs/adr/0005-the-collection-has-its-own-tables.md:12` — "This answers Q-I" reads as if the owner had answered it
Proof: the sentence before it gives the owner's decision about details, which says nothing about separate tables; Q-I is open and is what this ADR asks. `docs/CLAUDE.md` names "a derived reading written as the owner's" as a trap. On `main`, `docs/07-roadmap.md` M2 still says what they want to write down "is being asked"; only PR #72 corrects that.
Fix: "This ADR proposes an answer to Q-I", point to the roadmap for the owner's decision, and put "merge after #72" in the PR body.

### 8. direction · low · `docs/adr/0005-the-collection-has-its-own-tables.md:99` — half of the case against a JSON column comes from how the trial searched, not from JSON
Proof: searched by value (`json_each`, `jsonb_each_text`), "Ärger" is found and a piece of an id is not, on SQLite and on Postgres 16; on Postgres, the accepted store, even the plain text search finds it. The handoff's rule-4 citation (`docs/handoffs/2026-12-23-collection-foundations.md:28`) is loose too: rule 4 covers stored values, not text typed before the first save.
Fix: keep the reason that holds (the database refuses to lose a detail in use), drop the search one, and extend rule 4 to unsaved text or cite nothing.

**Follow-ups**
- `docs/08-open-questions.md`, Q-J: "Those went with the recording" contradicts Q-F above it; correct it even if the website ADR is declined.
- `api/src/constellate/main.py:22`: FastAPI now warns that the `root_path` parameter is deprecated; `docs/03` "One origin" requires it. the website ADR's real `/api` prefix would remove the need.

**What carried it**
`docs/02-domain-model.md` §3, "creators known only by name", read against ADR-0005's "comparing links": finding 1.

**After the pass** (the author's note): `1caaf4f` folds the findings, in Markdown only. `ee63e7c`
merges `main` (#72, #75) without a conflict; what is not Markdown in it was reviewed and merged there,
and the branch itself still adds documents only. Neither earns a second pass.

The website ADR (0006) that this report reads was withdrawn on 2026-12-23, when the owner decided
for two programs. The report calls it by its subject since, because the number names no file.
