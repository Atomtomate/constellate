# Client data: queries, view models and the search box

*Rests on no open decision. Music's fields follow [backend.md](backend.md) and change with #74.*

## What it owns and what it must not know

It owns the way from the contract to something an instrument can draw: one hook per endpoint, one
pure function per glance, and the three states of every request (no answer yet, an answer, a
failure). It must not know a skin, a slot or a pixel. Positions it gives out are in units of the
instrument's own space, and no colour or font is in it.

## The pattern

**A gateway, query hooks and a presentation model.** `api/client.ts` is the one gateway and TanStack
Query the cache, as today. New is the presentation model: a pure function that turns a glance into
what is drawn, so the arithmetic is tested without a browser and the drawing holds none. **Container
and presentational component** join them: a small container per topic calls the hook and the
function and hands plain props to the drawing.

Set aside: a store of the client's own (Redux, Zustand), since no state is not the server's or one
component's; one generic hook `useGlance(topic)`, which would lose the type the generated client
gives each path; a mapping layer over every response, since the contract's types are the client's.

## The interfaces

```ts
// hooks/: each a useQuery over api.GET and unwrap, like useSources
export function useTopics();                 // GET /topics            key ["topics"]
export function useMusicGlance();            // GET /music/glance      key ["glance", "music"]
export function useSearch(text: string);     // GET /search?q=         key ["search", q]

// lib/musicView.ts
type MusicGlance = components["schemas"]["MusicGlance"];
export type Star = { id: string; name: string; x: number; y: number };    // in the unit disc
export type MusicView = {
  stars: Star[];
  lines: { from: Star; to: Star; reason: string }[];
  last: Star | null;
  unplaced: { id: string; name: string }[];   // no year or heaviness yet: named, never dropped
};
export function musicView(glance: MusicGlance): MusicView;
```

```tsx
// components/GlanceState.tsx: the three states of a place, once
type Glance<T> = { data: T | undefined; error: unknown; refetch: () => unknown };
export function GlanceState<T>(props: { query: Glance<T>; children: (data: T) => ReactNode });

// routes/frontPage/MusicPlace.tsx: the container, whole
export function MusicPlace({ size }: { size: "large" }) {
  return (
    <GlanceState query={useMusicGlance()}>
      {(glance) => <StarGlass view={musicView(glance)} size={size} />}
    </GlanceState>
  );
}

// components/SearchBox.tsx: a form with role "search", an input, and a list of links
export function SearchBox(props: {
  text: string; onText: (next: string) => void;
  hits: readonly components["schemas"]["SearchHit"][] | undefined; error: unknown;
});
export function Search();    // routes/frontPage/Search.tsx: the container, holds the text
```

`GlanceState` draws nothing while there is no answer, since the frame is already there; the error
and a Retry when the request failed; the last good answer with a small mark when only a refresh
failed. One topic's failure stays in its place because its query lives in its place.

**The search** sends each change at once and hands the query's `signal` to the client, so the
browser drops the request before it. No timer: the budget is 150 ms, a request to one's own server
is far below it, and a delay can come when a measurement asks for one. It is off for an empty text
and keeps the last hits while new ones are on the way. The text stays out of the address, unlike the
filters of the other screens: it may name a person, and an address stays in the browser's history.
The hits are a plain list of links after the input, so Tab reaches them without a combobox.

## The file map

```
routes/frontPage/MusicPlace.tsx, Search.tsx
   -> hooks/useMusicGlance.ts, useSearch.ts   -> api/client.ts, api/errors.ts
   -> lib/musicView.ts                        -> api/schema (types only)
   -> components/GlanceState.tsx, SearchBox.tsx, instruments/music/
```

`src/layering.test.ts` holds all of it already: only `hooks/` and `api/` see the client, `lib/`
imports nothing above it, `components/` calls no hook of ours, a route module has one export. The
files stay flat, as in `hooks/` and `lib/` today; the stack plan's folder `glance/` can come once
ten files hurt.

`lib/topicPath.ts` gives the one address of a topic or an entry in it, `/topics/<key>` and
`/topics/<key>/<id>`, for drawers, frames, stars and hits. In step one one route, `routes/Topic.tsx`
at `/topics/:key/:id?`, answers both with the topic's name and that nothing is shown there yet, or
with `NotFound` for a key not in the list. A section's own pages later are routes of their own,
which the router prefers over the general one.

## How it is extended

- **A new topic, no instrument:** nothing here. **A new glance:** three new files (hook, view model
  with its test, container). The line in the registry is in [layout.md](layout.md).
- **A new field in a glance:** `schema.d.ts` regenerated, the view model, its test.
- **Writing from the front page:** a mutation hook like `useSignOut` that invalidates the glance;
  the key then moves to `api/queryKeys.ts`, as `web/CLAUDE.md` asks once a second module needs it.

## How it is tested

View models as plain functions in Node: every star is inside the unit disc, a glance always gives
the same places, an artist without year or heaviness is in `unplaced`, a line to an unplaced end is
left out. Hooks and containers through the real page over the scripted client, as `src/App.test.tsx`
does: a failed glance shows its Retry and leaves the rest; an empty text shows no hits, though the
hook still holds the last; any glance's 401 leads to the sign-in, as `sessionExpiry.ts` does today.
The echo of a typed letter is in the same frame, since the text is `Search`'s state alone.

## How big

Step one: `useTopics`, `topicPath`, `routes/Topic.tsx`, 45 lines. Step two: 180, and 90 of tests.

## Questions for the owner

None.
