# Backend: the topic index, the glances and the search

*Rests on decision 5 of the [stack plan](../front-page-plan/stack.md), §7: the topic order lives
behind the API. Music's fields are placeholders until #74 is rewritten. The first half holds in any
language; the second is how the Python package of ADR-0002 arranges it, and is all that a change of
language would touch.*

## What it owns and what it must not know

It owns which topics exist and in which order, what each topic says of itself at a glance, and what
a search finds. It must not know that there is a desk: no slot, size, position, colour or drawer is
in the contract. A topic must not know another topic, and none may read the log, because nothing on
the front page counts plays.

## The contract, in any language

```
GET /topics         -> { items: [{ key: string, name: string }] }          in the owner's order
GET /search?q=      -> { items: [{ topic: string, id: uuid, label: string,
                                   context: string | null }] }             topics in that order
GET /music/glance   -> { artists: [{ id: uuid, name: string, found_year: int | null,
                                     heaviness: number | null, themes: [string] }],
                         near: [{ from_id: uuid, to_id: uuid, reason: string }],
                         last_written_id: uuid | null }
```

- **Topics.** `key` is stable and a plain string, no enum, so that an old client shows a new topic
  as a drawer. No cursor, as `GET /sources` has none. Step one is this endpoint alone.
- **Every glance** answers 200 with empty lists for an empty topic, never 404; its lists are bounded
  and have no cursor; no figure in it comes from plays; writing is not here but in the topic's own
  routes. Music's: at most 200 artists, the last written about first; `heaviness` runs from 0,
  hushed, to 1, heavy, null until the owner places it; `found_year` is the owner's, apart from the
  row's own date; both ends of a `near` line and `last_written_id` are among `artists`.
- **The search.** `q` is 1 to 100 characters and not only spaces. Each topic gives at most 8 hits,
  matched case-blind on a name, with `%` and `_` taken literally; `context` is one line saying why
  it was found or what it is. Case-blind means "Ägypten" for "ägypten", which Postgres does in a
  UTF-8 locale and not in `C`, as #74 found.
- **Everywhere** the conventions of `docs/03`: the envelope, UTC instants, `no-store`, and the
  session, without which each answers 401.
- **From #74** the backend needs a lasting id per artist, the year found, the heaviness, the themes,
  the "near it, and why" rows and one time for "last written about". Nothing depends on how the
  tables hold them.

**Tested through the API**, which is language-neutral: the keys are unique and in order; no session
is a 401; every path of the contract that ends in `/glance` answers 200 on an empty database, one
test that reads the paths from the contract and so covers a new topic by itself; a search escapes
`%`; a hit names its topic; 201 artists give 200, and no `near` line names one left out. The
case-blind search is tested on Postgres.

## In the Python package

**The pattern.** A registry of topics, each a plain value, with its search as a strategy behind a
`Protocol`: one tuple, `TOPICS`, says what exists, and the search walks it and calls each topic's
own function. `services/sources.py` and its adapters already work this way. Each glance is a read
model, composed in the topic's service from bounded queries in its repo. Set aside: a base class or
a generic `Glance`, since #74 gave up one shape for every kind; topics that register themselves on
import, since then no file lists them; a search index, since one collection is small for `ILIKE`.

```python
# services/topics.py
@dataclass(frozen=True)
class Topic:
    key: str
    name: str
    search: Searcher | None = None    # step two; None until the topic has tables

TOPICS: tuple[Topic, ...] = (Topic("music", "Music"), ...)   # the owner's order
def search(s: Session, *, q: str) -> list[tuple[Topic, Hit]]: ...

# services/search.py: the interface alone, as services/sources.py is for adapters
@dataclass(frozen=True)
class Hit:
    id: uuid.UUID; label: str; context: str | None
class Searcher(Protocol):
    def __call__(self, s: Session, *, q: str, limit: int) -> list[Hit]: ...
```

The routers' Pydantic models are the shapes above and nothing more: `TopicsResponse`, `SearchHit`,
`MusicGlance` with `GlanceArtist` and `NearLine`.

**The file map.**

```
api/routers/topics.py, search.py -> services/topics.py -> services/music.py -> services/search.py
api/routers/music.py             -> services/music.py  -> repos/music.py    -> models/music.py
```

`search` sits beside the registry, since in `services/search.py` it would close a circle. The
routers join `protected` in `main.py`. `check_layering.py` holds this as it is; step two adds a rule
that no topic's service reaches a repo of the log ([checks](checks.md)). A topic's search is
`name.icontains(q, autoescape=True)` in its repo, an escaped `ILIKE`.

**How it is extended.**

- **A topic by name only:** one line in `TOPICS`. Every client shows it as a drawer.
- **A topic with a glance and a search:** five new files (migration, `models/`, `repos/`,
  `services/`, `routers/`) and a test file; a line each in `models/__init__.py`, `TOPICS` and
  `main.py`; the contract regenerated.
- **The order becomes the owner's to edit:** a small table and `repos/topics.py`, which sort
  `TOPICS` by it. The contract does not change.

## How big

Step one: about 70 lines and 35 of tests. Step two: about 270 and 200 of tests, #74's tables apart.

## Questions for the owner

1. **Which topics does the list start with, and in which order?** (a) The design sketch's, in its
   order: the page is whole on the first day, and most drawers are empty. (b) Music alone, the
   others as each is designed: nothing is empty, but the page will not look like the desk for a long
   time. (c) A list the owner gives now: exact, at the cost of a few minutes of theirs.
   **Recommended: (a).** Each later change is one line until the order is editable.
