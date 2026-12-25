# Instruments: what one topic draws, with Music as the example

*Rests on decision 3 of the [stack plan](../front-page-plan/stack.md), §7, the owner's: the
instruments are rebuilt here as components. Decision 1, what a star's size means, is open and
changes one field.*

## What it owns and what it must not know

An instrument owns how one topic looks at a glance: a drawing from that topic's view model, at the
sizes it declares, in the box `BOX` gives each size. It must not know the skin, where its slot lies,
the API, the hooks or another instrument. It reads the skin only through the names in `TOKENS`, and
its data only through the props its container hands it.

## The pattern

**A presentational component**, props in and SVG out, and **a registry** of them with one small
factory, `instrument`, that ties the sizes an instrument declares to the sizes its drawing accepts,
so the compiler refuses a size it cannot draw. Hover and focus are CSS on links, so no state lives
in an instrument and a hover renders nothing.

Set aside: a base component or a lifecycle that every instrument fills in, since a function of props
needs none; loading each instrument lazily, since the script is 92 KB of a 130 KB budget today and
an instrument is a few kilobytes, which is a measurement to watch, not a mechanism to build; Canvas,
which the stack plan keeps for an instrument with thousands of moving marks, and none has them.

## The interfaces

```ts
// components/instruments/instrument.ts
export type Instrument = { sizes: readonly Size[]; Place: ComponentType<{ size: Size }> };
export function instrument<S extends Size>(
  sizes: readonly S[], Place: ComponentType<{ size: S }>,
): Instrument;     // one cast inside: plan hands a Place only a size from its own list

// components/instruments/music/StarGlass.tsx, with StarGlass.css beside it
export function StarGlass(props: { view: MusicView; size: "large" }): JSX.Element;
```

`instrument(["large", "wide"], MusicPlace)` does not compile while `MusicPlace` takes `"large"`
alone; a trial with the compiler here confirmed it.

**Music, worked through.** `MusicPlace` ([client-data](client-data.md)) hands `StarGlass` the view
and the size. The glass is one `<svg viewBox="0 0 480 480">`, the large box, with three groups:

- **Lines**, drawn first, one `<line>` per pair in `view.lines`; the reason is the line's `<title>`
  until the design asks for more.
- **Stars**, one `<Link>` each, holding a `<circle>` and the name as `<text>` of at least 12 units.
  The view's unit disc is mapped to the box in one line, `240 + 220 * x`. A star links to the
  artist's entry, `topicPath("music", id)`. The last written about wears a ring in `--accent`.
- **Not yet placed**: a line under the disc, "3 not yet placed", linking to the topic.

Hover and focus: `a:hover circle, a:focus-visible circle { stroke: var(--accent) }`. A router `Link`
inside an SVG renders an SVG `<a>` and navigates; a trial in jsdom confirmed both. The CSS names
only tokens, no colour and no filter. At its bound of 200 artists and their lines the glass has
about a thousand elements, a third of the page's budget; if that pinches, names far from the last
written about go first. A star's radius is one value in CSS until decision 1 is answered; then
`Star` gains an `r` from `musicView`, and the glass reads it.

**How places connect.** The stack plan lets an instrument name points on itself and a skin draw a
pipe between two of them. No step needs it yet, so it is not built. When a skin first draws one,
`Instrument` gains `ports: Record<string, [x, y]>`, in fractions of its box; the skin's scene gains
`pipes`, pairs of slot and port; `Place` carries its ports to the room. A pipe joins slots, not
topics, so it disappears when either end goes to a drawer. It is furniture and carries no data.

## The file map

```
components/instruments/instrument.ts          -> lib/plan.ts (Size)
components/instruments/music/StarGlass.tsx    -> lib/musicView.ts (types), lib/topicPath.ts
routes/frontPage/MusicPlace.tsx, instruments.ts -> components/instruments/
```

An instrument imports `instrument.ts`, `lib/`, React and the router's `Link`. Never a skin, never
another instrument's folder, never a hook ([checks](checks.md)).

## How it is extended

- **A new instrument:** two files here (drawing and CSS), three in [client-data](client-data.md)
  (hook, view model with its test, container), one line in `instruments.ts`, its answer in the
  performance fixtures. Nothing in a skin, the layout or the other instruments changes.
- **A new size for an instrument:** the drawing's `size` widened, the registry line, and a branch in
  the drawing. The compiler names the line that lags.
- **A new token an instrument needs:** [skins.md](skins.md), "A new token".

## How it is tested

What is this client's own: the mapping and the selection are in `musicView` and tested there. The
drawing is held by the checks: no colour literal, no filter, only names from `TOKENS`, no import of
a skin. The performance fixture for Music is at its bound, 200 artists and 400 lines, so hover is
timed on the most the glass can draw: p95 frame at most 20 ms, 33 ms at a fourfold slowdown.

## How big

Step two: `instrument.ts` 15 lines, `StarGlass.tsx` 110, `StarGlass.css` 40. No step one part.

## Questions for the owner

1. **When something near an artist is in another topic, a channel say, does the glass show it?** (a)
   No: the glass draws lines between artists only, and the artist's page shows every near row. One
   topic's glance stays one topic's. (b) The glass draws such entries on an outer ring with their
   topic's name: the music glance then reads another topic's names, against "a topic does not know
   another", and needs a shared name lookup in the backend first. (c) A pipe to the other topic's
   place: pipes then carry data, a seam of its own. **Recommended: (a)**, and (b) can follow once
   the design wants it, since the glance's schema only grows.
