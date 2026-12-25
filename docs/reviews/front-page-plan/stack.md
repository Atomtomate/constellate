# The front page: how the desk is built

*2026-12-25. A plan for `impl-director`. Of the five decisions in §7 one is still open, and the
architecture that follows from this plan is in [`../front-page-architecture/`](../front-page-architecture/README.md).*

**What it is about.** The design kit's first draft of the front page is a desk: a cabinet drawn in
wood, brass and leather. Across its top a row of cards for people, a name plate with the search,
and a row of tear-off calendar leaves for dates. On the leather below, one *instrument* per topic:
a star glass for Music in the middle, a strip of thumbnails for YouTube, a progress gauge for video
games, and so on, each drawing how that topic stands. Along the front, a row of *drawers*, one per
topic that has no instrument on the desk. A wider window brings more instruments onto the leather;
a narrower one sends them back to their drawers. The kit's `FIRST-DRAFT.md` asks for the logic to be
built apart from the drawing, because the materials and borders will be redone.

**What was read.** The design kit's `FIRST-DRAFT.md` and its three desk iterations (no newer commit
came meanwhile); `docs/00`, `03`, `08`, ADR-0002, the client's and API's instructions, the design
branch's record, and #74. The notes on decoupling are those the brief lists; no others were found.

## 1. What the sketch is, and what the iterations show

The sketch is about 550 lines of plain JavaScript that build the whole desk as one SVG string and
put it into the page. A layout function picks, from the window's size, how many extra instruments
fit and where; every resize rebuilds and replaces the entire picture. Its data is invented and lives
in the same files as the drawing: Music's artists are an array at the top of the star glass's code.
Its materials are fourteen WebP textures, baked from noise by a Python script and inlined as base64,
which makes the page 885 KB (629 KB compressed, of which the code is 31 KB).

The iterations show where the seam runs. `frontdesk2wide` is byte for byte `frontdesk2`. From
`frontdesk` to `frontdesk2` three things changed: the materials (noise filters became baked
textures), the geometry (a fixed desk became one that adapts to the window) and how many topics have
an instrument (four more). What each instrument shows, the search, and one ordered list with drawers
stayed. So materials, geometry and slots are the drawing, and change between iterations; the order,
who gets a slot, and each instrument's data are the logic, and did not.

## 2. Measured: the sketch in Chromium

Playwright and Chromium, headless, on this four-core container, the page read from disk, each width
without and with a fourfold CPU slowdown; script and raw output are in the pull request. Frame times
are gaps between animation frames, 16.7 ms being smooth. Absolute times are this machine's, with
software rasterising, so §5 gates hard only on what does not depend on the machine.

| Width | Load, ×1 / ×4 | Script at load, ×4 | Hover p95 frame | Resize step, median / p95 |
|------:|------:|------:|------:|------:|
| 390 | 133 / 463 ms | 168 ms | 16.8 ms | 54 / 96 ms |
| 1200 | 81 / 465 ms | 140 ms | 33 ms | 95 / 271 ms |
| 1920 | 87 / 464 ms | 132 ms | 117 ms | 170 / 444 ms |
| 3440 | 114 / 506 ms | 127 ms | 350 ms | 391 / 868 ms |

- **Hover stutters in proportion to the screen, and script is not why.** Sweeping the pointer over
  the desk ran 5 to 6 ms of script in total, yet at 3440 one frame in twenty took a third of a
  second. The cause is the 92 to 124 elements that carry an SVG filter (blurred shadows, an
  engraving effect): each hover repaints their layer, and the filters are recomputed. With the
  filters removed, the 95th percentile was 16.7 ms at 1920 and at 3440. Giving the desk and its
  overlay layers of their own brought it to 17 and 50 ms, with single frames still over 100 ms;
  turning the background into an image did not help, since the foreground has filters too.
- **Resize stutters because everything is rebuilt.** Each resize spends 9 to 16 ms of script
  building the string (42 to 60 ms at ×4), then the whole picture is rasterised again. Thirty-eight
  long tasks in forty resize steps at ×4. The first iteration, which only scales, has no script
  cost but a similar raster cost.
- **Load is fine; weight is not.** The load event comes within 0.13 s, 0.5 s at ×4, but 0.6 MB of
  textures sit inside the HTML, harmless only because the page is read from disk. The page has
  2,078 elements at 390 and 2,599 at 3440; today's built website is 92 KB of compressed script.
- **The phone is not served at all.** At 390 wide the desk is scaled to a quarter: 16 px text is
  drawn about 4 px high. This is the phone version `FIRST-DRAFT.md` calls missing.

## 3. The stack for the presentation

**React draws the desk as SVG, one component per part, and ADR-0002 does not change.** SVG keeps
text as text and instruments as links a keyboard reaches and a screen reader names, sharp from a
phone to an ultrawide screen. React writes it as components instead of a string, so a hover changes
one class and a resize only the places whose size changed. No new language or runtime dependency:
React, TypeScript, Vite, TanStack Query and the generated client, as today.

- **Canvas only where an instrument needs it**, say one with thousands of moving marks, inside its
  own place (§4b allows it). Nothing in the sketch needs it: its stutter is filters, not script.
- **No filter on anything that repaints.** Shadows and engraving are baked into the textures or
  drawn as soft gradients; the hover outline sits on its own compositing layer. This one rule is
  what the measurement says buys smooth hover.
- **Resize re-plans only when the plan changes.** The layout function runs on resize, but its
  result is compared with the last one: within a tier (the same instruments, in the same places)
  only the scale changes, which costs no rendering. A tier change re-renders the desk once.
- **The textures leave the HTML**: files Vite fingerprints, cached for good, at one and two times
  the pixel density. The desk paints in flat colours first and the textures fill in; none blocks the
  search. Their baker, which makes them from noise, comes along (decision 3).
- **Fonts are served by the site itself**, subset: the sketch's two display faces come from a font
  service, both are under the Open Font License, and a private site asks no third party.
- **The search and the drawers are HTML over the SVG**, as the sketch already does with its input:
  a real form, real buttons and links, in tab order, positioned over the picture.

## 4. Three seams, concretely

### a. Backend and presentation

**One small index, and one glance per topic.** `GET /topics` returns the topics in the owner's
order: a stable key, a name, and whether anything is in it. Each topic with something to show has
its own `GET /<topic>/glance`, whose response is that topic's own schema in the contract: what
stands now, bounded, never paginated. Music's would give artists with the year found, where they
sit from hushed to heavy, their themes, the "near it, and why" rows, and the last one written
about. `GET /search?q=` searches every topic and returns hits with a topic key, an id, a label and
a line of context.

Per topic rather than one call, because topics are developed apart and go deep in their own ways:
one response for all would make each topic's change a change to all, and one slow topic would hold
up the page. It costs about ten small requests on one origin; a combined call can come later as a
sum of the glances, without touching them.

What the client may assume, and every glance endpoint must hold: an empty topic answers 200 with
an empty glance, never 404; a glance is built from what the owner chose and wrote, never from
plays, since nothing records them; the conventions of `docs/03` hold (UTC instants, the error
envelope, `no-store`), so the client caches in memory for the session; one topic's failure is one
place's error state. The order is the owner's data, behind the API (decision 5); which topics have
an instrument is each client's business, and a topic without one is a drawer, so a new topic shows
on an old client unchanged. Search is the one piece crossing topics: a protocol in
`services/search.py` each topic's service implements, as `services/sources.py` declares adapters.

### b. Logic and drawing inside the client

The logic decides *what*; a *skin* decides *where and how it looks*. In `web/src/`, inside the
sections `web/CLAUDE.md` already has:

- Logic: `lib/desk/plan.ts`, `plan(viewport, order, instruments, slots)`, which gives each slot a
  topic and makes the rest drawers; `lib/glance/music.ts`, Music's glance turned into what the glass
  draws, in unit coordinates; `hooks/useTopics.ts` and `hooks/glance/useMusicGlance.ts`, the
  queries; `routes/FrontPage.tsx`, which wires them, with `routes/frontPage/instruments.ts`, the
  registry of the instruments this client has.
- Drawing: `components/instruments/music/`, the star glass, props in and SVG out; and
  `components/skins/desk/`, the furniture, frames, plates, drawer fronts, slots and textures.

A skin is one module that gives: its **slots** for a window size (rectangles with a size class, and
optionally the topic a slot is built around, since some topics are part of the page's own
structure, as Music is in the middle of the desk); the furniture drawn around the placements it is
handed; a frame, a name plate and a drawer front; and its colours and materials as CSS custom
properties, which instruments read through a context rather than by importing the skin. An
instrument declares the sizes it can be drawn at. So a new material is a change to the skin's CSS
and textures; a new desk is a new skin with new slots; neither touches `lib/`, `hooks/` or the
instruments. Places reaching into each other, as the owner allows, is the skin's to draw: an
instrument can name points on itself, and the skin draws the pipe between two of them.

The phone becomes a second skin over the same logic (decision 4): one column, search on top,
drawers below; the owner has said computer and phone need not share a design. A third skin of
plain boxes serves the tests, so the logic is always tested against two skins.

### c. Topic and topic: adding one

Walk-through for a topic that does not exist, say films. Backend:

1. A migration and `models/films.py`, in whatever shape the collection's ADR settles.
2. `repos/films.py`, `services/films.py` (the glance, and the search protocol).
3. `api/routers/films.py` with its schema, registered in `main.py`.
4. Its key in the topic order (a row of data once the order is the owner's to edit).
5. `api/openapi.json` regenerated; tests under `api/tests/`.

At this point the client already shows films as a drawer, with no change. For an instrument:

6. `web/src/api/schema.d.ts` regenerated.
7. `hooks/glance/useFilmsGlance.ts`; `lib/glance/films.ts` with its test.
8. `components/instruments/films/`, and one line in `routes/frontPage/instruments.ts`.

A check can enforce: contract and client current (existing); instruments and skins never importing
each other, `lib/desk/` free of React (`src/layering.test.ts`, extended); no colour literal or SVG
filter in an instrument; every registered instrument with a hook, a component and sizes; every
glance 200 on an empty database (a parametrised API test); no topic's service importing the log's
repositories, which holds "nothing counts on plays" (`scripts/check_layering.py`). No check can say
that an instrument belongs on the desk, or that the page stays one page and not a grid of widgets:
that is review's, and the owner's.

## 5. "Extremely responsive": budgets

Both meanings: the page answers at once, and it fits the window. A Playwright script in `web/perf/`
measures the production build, the API answered from fixtures, at 390, 1200, 1920 and 3440, as a new
step of `web.yml`. Shared CI machines are noisy, so the timings fail only at twice their budget, and
each PR's Measured section reports them against it. "More room, more instruments" means: never
fewer instruments in a wider window, and every topic placed exactly once.

Timings:

| What | Budget |
|------|--------|
| Hover and focus, 60-step sweep | p95 frame ≤ 20 ms and no long task; ≤ 33 ms at CPU ×4 |
| Resize within a tier, 40 steps | no frame over 50 ms; ≤ 4 ms of script per resize |
| Resize across a tier | the step that changes the plan ≤ 100 ms; ≤ 200 ms at ×4 |
| Typing in the search | echo in the same frame; hits ≤ 150 ms after typing stops |
| First paint, CPU ×4 | ≤ 1.0 s, with the search usable by then |

Hard gates, which do not depend on the machine:

| What | Budget, and how it is checked |
|------|--------|
| Script for the page | ≤ 130 KB compressed before textures, from the build's output |
| Textures | ≤ 400 KB at 1×, none inside the HTML, none blocking paint |
| Filters | none in instruments or on anything that repaints: a test over the files |
| Sideways scroll | none at any width from 320 to 3840, in steps of 40 |
| Smallest text | ≥ 12 px as drawn, at every width |
| More room, more instruments | a property test of `plan` against every skin |
| Arriving data | one topic's data re-renders its place only: React's Profiler in a test |
| Elements | ≤ 3,000 at 3440 |

## 6. The first step

**First the frame, on no new tables; then Music and search together, once #74 is rewritten for
music.** Step one: `GET /topics`, the order a constant in `services/topics.py`; `/` becomes the
front page (the timeline stays at `/timeline`); `plan` and its property tests; the desk skin as
React components, without filters, textures as files; every topic a drawer; the phone skin at its
least, search and drawers; the performance script and its gates in CI. It needs nothing from #74,
and it is where the measured problems are solved.

Step two: Music's glance and instrument, and search over Music's entries, on the same tables; a
search with nothing to find is not worth building first. From #74: a lasting id per artist; a year
found that the owner sets, apart from the row's date; a structured place from hushed to heavy;
themes; the "near it, and why" rows; what "last written about" reads (a rewritten text or a dated
note, open in `sections/music.md`); case-blind search in a UTF-8 locale, as #74 noted; and what a
star's size means (decision 1).

## 7. Decisions for the owner

*Where they stand on 2026-12-25, as the coordinating session reported them. **The owner answered 3
and 4**, each asked with options: "Rebuild it in public (Recommended)" and "Its own simple page
(Recommended)". **The coordinator settled 2 and 5** as following from what was already decided, and
told the owner, who may still object. **1 is open** and belongs to the second step.*

1. **What a star's size means in Music.** It showed plays, which nothing records. (a) How many
   "near it" lines the artist has: free, a constellation's own measure, though new artists start
   small. (b) A weight the owner sets: exact, one more field to keep up. (c) How much is written:
   free, but it rewards long text, which is not to be the usual way. (d) Plays from the history
   files: the log rests and #74 keeps the collection apart from it. (e) One size for all.
   **Leaning: (a), with (e) until lines exist.**
2. **Where People may appear.** People is private. (a) The front page is the owner's alone, behind
   the sign-in, and is never what is handed over; a list handed to somebody is a page of its own
   whose endpoints never serve People. (b) One front page with a shared mode that hides People:
   a second path through every instrument, and one mistake leaks. **(a), the coordinator's reading,
   2026-12-25:** `docs/00` keeps everything private until the owner hands a chosen part to somebody.
   People stays a drawer until the topic is designed.
3. **Whether the sketch's art and code move into this public repository.** (a) Port, not copy: the
   instruments and the desk are rewritten as React components here, and the texture baker comes
   along, since it makes its textures from noise and holds nothing private; the look becomes public
   and copyable. (b) The skin stays private, as a package the build fetches: the look stays private,
   but CI then needs a credential for the private repository, and a contributor cannot build the
   page. (c) Copy the sketch's files: fastest, but it brings the invented data and the string
   building the measurement faults. **Decided by the owner, 2026-12-25: (a).** Prompts, logs and
   private or sample data never come.
4. **The phone version.** (a) A skin of its own over the same logic: search, the instruments that
   have a narrow size, drawers; it starts as search and drawers only. (b) The desk scaled: today 4
   px text. (c) No front page on the phone, only adding by Share. **Decided by the
   owner, 2026-12-25: (a)**, starting with the search and the list of topics.
5. **Where the topic order lives.** (a) Behind the API, a constant first and a table the owner edits
   later: every client shows one order. (b) In each client: no table, but the phone and the
   computer can drift apart. **(a), the coordinator's reading, 2026-12-25:** the order
   is the owner's data, and the API is the only path to data (ADR-0002). Its table belongs to the
   collection's ADR.

Set aside: changing ADR-0002, which nothing here needs; what the picture may draw on, the
coordinator's open question of 2026-12-23, since every glance draws on the collection alone and the
history files can join later as a topic; the look itself, which stays the design sessions'.

## 8. Where this plan ends

The cut into lanes is `impl-director`'s, after the owner's answers. It takes from here the file map
(§4b), the checks (§4c) and the budgets (§5) as step one's acceptance, the measurement script as
baseline, and the order: step one needs nothing from #74; step two waits on its rewrite for music
and on decision 1. Likely, for it to redraw: the frontend owns the skin, `plan` and the perf script;
the backend `/topics`, then glances and search; the database waits for #74.
