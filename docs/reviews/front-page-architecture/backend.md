# Backend: the topic index, the glances and the search

*Rests on decision 5 of the [stack plan](../front-page-plan/stack.md), §7: the topic order lives
behind the API. Names from the music tables are placeholders until #74 is rewritten.*

## What it owns and what it must not know

It owns which topics exist and in which order, what each topic says of itself at a glance, and what
a search finds. It must not know that there is a desk: no slot, size, position, colour or drawer is
in the contract. A topic must not know another topic, and none may read the log, because nothing on
the front page counts plays.

## The pattern

**A registry of topics, each a plain value, with its search as a strategy behind a `Protocol`.** One
tuple, `TOPICS`, says what exists; the search walks it and calls each topic's own search function.
This is what `services/sources.py` and its adapters already do. **Each glance is a read model**: a
response made for one question, composed in the topic's service from bounded queries in its repo.

Set aside: a base class or a generic `Glance`, since #74 gave up one shape for every kind; topics
that register themselves on import, since then no file lists them; a search index, since one owner's
collection is small enough for `ILIKE`.

## The interfaces

```python
# step one: GET /topics alone.   services/topics.py
@dataclass(frozen=True)
class Topic:
    key: str                          # stable; the client's registry and the paths use it
    name: str
    search: Searcher | None = None    # step two; None until the topic has tables

TOPICS: tuple[Topic, ...] = (Topic("music", "Music"), ...)   # the owner's order

# api/routers/topics.py      GET /topics -> TopicsResponse
class TopicOut(BaseModel):
    key: str; name: str    # key a string, no enum: an old client shows a new topic as a drawer

class TopicsResponse(BaseModel):
    items: list[TopicOut]     # in the owner's order; no cursor, as GET /sources has none

# step two: the search and Music's glance.   services/search.py, the interface alone
@dataclass(frozen=True)
class Hit:
    id: uuid.UUID; label: str; context: str | None   # context: why found, or what it is

class Searcher(Protocol):
    def __call__(self, s: Session, *, q: str, limit: int) -> list[Hit]: ...
def search(s: Session, *, q: str) -> list[tuple[Topic, Hit]]: ...   # services/topics.py; 8 a topic

# api/routers/search.py      GET /search?q=     q: 1 to 100 characters, not only spaces
class SearchHit(BaseModel):
    topic: str; id: uuid.UUID; label: str; context: str | None    # topics in the owner's order

# api/routers/music.py       GET /music/glance -> MusicGlance
class GlanceArtist(BaseModel):
    id: uuid.UUID
    name: str
    found_year: int | None    # the owner's, apart from the row's own date
    heaviness: float | None   # 0 hushed, 1 heavy; null until the owner places it
    themes: list[str]

class NearLine(BaseModel):
    from_id: uuid.UUID; to_id: uuid.UUID; reason: str    # both ends are in `artists`

class MusicGlance(BaseModel):
    artists: list[GlanceArtist]            # at most 200, the last written about first
    near: list[NearLine]
    last_written_id: uuid.UUID | None      # one of `artists`
```

Every glance keeps four promises: an empty topic is 200 with empty lists; the lists are bounded and
have no cursor; no figure comes from plays; errors are the envelope of `docs/03`. Writing is not
here; it belongs to each topic's own routes. **From #74 the backend needs** a lasting id per artist,
the year found, the heaviness, the themes, the "near it, and why" rows and one time for "last
written about". Nothing here depends on how the tables hold them.

## The file map

```
api/routers/topics.py, search.py -> services/topics.py -> services/music.py -> services/search.py
api/routers/music.py             -> services/music.py  -> repos/music.py    -> models/music.py
```

`search` sits beside the registry, since in `services/search.py` it would close a circle. The
routers join `protected` in `main.py`, so all of it needs a session. `check_layering.py` holds this
as it is; step two adds a rule that no topic's service reaches a repo of the log
([checks](checks.md)). A topic's search is one `ILIKE` with escaping in its repo (`name.icontains(q,
autoescape=True)`). It finds "Ägypten" for "ägypten" on Postgres in a UTF-8 locale and never on
SQLite, so that test is on Postgres.

## How it is extended

- **A topic by name only:** one line in `TOPICS`. Every client shows it as a drawer.
- **A topic with a glance and a search:** five new files (migration, `models/`, `repos/`,
  `services/`, `routers/`) and a test file; a line each in `models/__init__.py`, `TOPICS` and
  `main.py`; the contract regenerated.
- **The order becomes the owner's to edit:** a small table and `repos/topics.py`, which sort
  `TOPICS` by it. The response does not change.

## How it is tested

Through the API, as `api/tests/CLAUDE.md` asks. Step one: the keys are unique, the order is that of
`TOPICS`, no session is a 401. Step two: every path of the contract that ends in `/glance` answers
200 on an empty database, one test that reads the paths from `app.openapi()` and so covers a new
topic by itself; a search escapes `%`; a hit names its topic; 201 artists give 200, and no line of
`near` names one that was left out.

## How big

Step one: about 70 lines and 35 of tests. Step two: about 270 and 200 of tests, #74's tables apart.

## Questions for the owner

1. **Which topics does the list start with, and in which order?** (a) The design sketch's, in its
   order: the page is whole on the first day, and most drawers are empty. (b) Music alone, the
   others as each is designed: nothing is empty, but the page will not look like the desk for a long
   time. (c) A list the owner gives now: exact, at the cost of a few minutes of theirs.
   **Recommended: (a).** Each later change is one line until the order is editable.
