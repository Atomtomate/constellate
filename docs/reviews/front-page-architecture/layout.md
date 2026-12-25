# Layout: which topic gets which slot

*Rests on decision 5 of the [stack plan](../front-page-plan/stack.md), §7: the order comes from the
API.*

## What it owns and what it must not know

It owns one decision: given the topics in the owner's order, the instruments this client has and the
slots a skin offers at this width, which topic stands where and which is a drawer. It must not know
where a slot lies, what it looks like, or that the skin is a desk. It knows a slot's name and size
class; the coordinates stay in the skin. The stack plan had rectangles here; nothing in the planning
reads them, so they went.

## The pattern

**A pure function at the core, and a registry it reads through a parameter.** The function assigns
by first fit in priority order: topics in the owner's order, each taking the first free slot that
suits it. The window is outside, in one hook. The registry of instruments is a plain object, one
line per topic, as `KINDS` and `GROUPS` are today.

First fit is enough because the owner's order *is* the priority: a topic further up is never moved
aside for one below. Set aside: a best matching over all slots, which now and then places one more
instrument and cannot be explained to the person looking; a grid library with dragging, which makes
the page the grid of widgets it is not to be; container queries alone, since CSS cannot turn an
instrument into a drawer.

## The interfaces

```ts
// lib/plan.ts: pure, no React
export type Topic = components["schemas"]["TopicOut"];
export type Size = "small" | "wide" | "large";

/** The box an instrument is drawn in, in units; a skin shows a unit as one pixel or more. */
export const BOX: Record<Size, { width: number; height: number }>;
//   first values: small 160 x 160, wide 300 x 150, large 480 x 480

export type Slot = { id: string; size: Size; topic?: string };   // topic: kept for that one
export type Scene = { minWidth: number; slots: readonly Slot[] };
export type Plan = { placed: { slot: Slot; topic: Topic }[]; drawers: Topic[] };

/** The widest scene that fits; scenes are in ascending order and the first starts at 0. */
export function sceneFor(scenes: readonly Scene[], width: number): Scene;
export function plan(
  topics: readonly Topic[], sizesOf: (key: string) => readonly Size[], slots: readonly Slot[],
): Plan;

// hooks/useScene.ts
export function useScene(scenes: readonly Scene[]): Scene;

// routes/frontPage/instruments.ts: the registry, its only export
export const INSTRUMENTS: Partial<Record<string, Instrument>> = {
  music: instrument(["large"], MusicPlace),          // both from instruments.md
};
export const SKINS: readonly Skin[] = [phone, desk];  // routes/frontPage/skins.ts; by first scene
```

**A scene is a fixed picture for a range of widths**, and a skin has a short table of them. Between
two scenes only the scale changes, in CSS. `useScene` is `useSyncExternalStore` over the window's
`resize` event with `sceneFor` as its snapshot. The scenes are module constants, so within a range
the snapshot is the same object and React renders nothing: "resize within a tier" holds without a
comparison of our own.

**`routes/FrontPage.tsx` wires it:** `useTopics`; `useScene` over the scenes of all skins, joined
once at module level; `plan`; then the `Room` of the skin the scene belongs to, with the search, the
placed instruments and the drawers. While the topics are on the way the room stands empty and the
search works; if they fail, `ErrorNotice` stands above it.

A slot kept for a topic stays empty until that topic has an instrument, and the skin draws the empty
place. A topic whose instrument suits no free slot is a drawer. So every topic appears exactly once.

## The file map

```
routes/FrontPage.tsx -> routes/frontPage/instruments.ts, skins.ts
                     -> hooks/useScene.ts, useTopics.ts -> lib/plan.ts
components/skins/, components/instruments/ -> lib/plan.ts (types, BOX)
```

Nothing below `routes/` knows both a skin and an instrument. `App.tsx` gets `/` as the front page
and `/topics/:key/:id?`; the timeline stays at `/timeline`. A new rule in `src/layering.test.ts`
keeps React out of `lib/`; the others exist.

## How it is extended

- **A new topic:** nothing.
- **A new instrument:** one line in `instruments.ts`; the rest is in
  [instruments.md](instruments.md).
- **More room for more instruments:** one scene in the skin's table.
- **A new skin:** one line in `skins.ts`. Choosing between two skins at one width would be a new
  input to `FrontPage`, and waits until there are two.
- **A new size class:** an entry in `BOX`, then the skins that offer it and the instruments drawn at
  it. The types name each place that is missing.

## How it is tested

"More room, more instruments" is a property, tested by a loop with a seeded shuffle, no library: for
each skin's real scenes, 200 random orders and sizes per topic. Every topic is placed or a drawer,
never both; a kept slot holds only its topic; and **a topic with a place in one scene keeps a place
in every wider scene of that skin**, which is stronger than counting.

A trial of the function on 200,000 invented cases: when the wider scene lists the narrower one's
slots in the same order, among new ones, no topic lost its place; with the shared slots in another
order, 4,636 cases did. So this is a rule for a skin's table, and the test finds a table that breaks
it.

`FrontPage` is tested over a small skin written in the test file, put in place of `skins.ts` with
`vi.mock`, as the client is today: a resize within a scene renders nothing, into a new scene once.

## How big

Step one: `plan.ts` 45 lines, `useScene.ts` 15, `FrontPage.tsx` 40, the two registries 15; tests 90.

## Questions for the owner

1. **Does a topic with nothing in it get its instrument, drawn empty, or a drawer?** (a) The
   instrument, empty: the desk looks the same from the first day, and an empty glass in the middle
   invites the first entry. (b) A drawer until something is in it: no empty instrument, but the desk
   starts as a row of drawers and rearranges itself as things are added; it costs a field saying
   that a topic is empty, and one condition. **Recommended: (a).**
