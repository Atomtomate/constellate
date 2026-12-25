# Skins: the desk, the phone, and what they give

*Rests on decisions 3 and 4 of the [stack plan](../front-page-plan/stack.md), §7, both the owner's:
the look is rebuilt here in the open, and the phone has a simple page of its own.*

## What it owns and what it must not know

A skin owns where things stand and how they look: its scenes, the furniture, the frame around each
place, the name plate that holds the search, the drawer fronts, the materials, textures and fonts.
It must not know what a topic holds, the API, the hooks or any instrument. It is handed each place's
content as finished elements and puts them where its scene says.

## The pattern

**Strategy**, chosen by the window's width: two skins behind one interface, and `FrontPage` does not
know which one draws. **Composition by props**: the room receives the search, the places and the
drawers as elements and arranges them, as a layout component does. **Design tokens** carry the
materials: a short list of CSS custom properties that every skin sets and instruments read. They
cascade through the page, so an instrument needs neither an import nor a React context to find them;
the stack plan's context is set aside for that reason.

Set aside: a theme object in JavaScript, which renders on every change of material and puts colours
where the check for colour literals cannot see them; a skin per component, chosen at each call site,
which spreads the choice over every file.

## The interfaces

```ts
// components/skins/skin.ts
export type Place = { slot: Slot; topic: Topic; content: ReactNode };
export type RoomProps = {
  scene: Scene; search: ReactNode; places: readonly Place[]; drawers: readonly Topic[];
};
export type Skin = { scenes: readonly Scene[]; Room: ComponentType<RoomProps> };

// lib/tokens.ts: the names a skin sets and an instrument may read; nothing else crosses
export const TOKENS = [
  "--ink", "--ink-soft", "--accent", "--line", "--surface", "--font-display", "--font-text",
] as const;

// components/skins/desk/scenes.ts: what only the desk knows
type Point = readonly [x: number, y: number];          // units from the top left
type DeskScene = Scene & { height: number; plate: Point; at: Record<string, Point> };
export const SCENES: readonly DeskScene[] = [
  { minWidth: 960, height: 640, plate: [330, 24],
    slots: [{ id: "centre", size: "large", topic: "music" }, ...], at: { centre: [240, 130] } },
  ...                                                  // 1440, 2200, 3000: more slots each
];
```

**A scene is drawn at its own `minWidth` in units**, and CSS alone scales the stage to the window:
`container-type: inline-size` on the room, `--u: calc(100cqw / <minWidth>)` on the stage, every
position, size and font a multiple of `--u`. So a unit is never under a pixel, and text set at 12
units is never under 12 px: the hard gate holds by construction, and the check confirms it.

**The furniture is HTML boxes with CSS backgrounds; instruments and drawn ornament are SVG.** Wood
and leather are `background: image-set(url(oak-1x.webp) 1x, url(oak-2x.webp) 2x) #6e4828`: the flat
colour paints first, Vite fingerprints the files, the browser takes the density it needs. This
departs from the stack plan's "the desk as SVG", on a trial here: a page with eight places of 40 to
90 linked marks, its materials once as CSS backgrounds and once as SVG patterns, no filters. Hover
was smooth in both, 16.8 ms at p95. Resizing had a p95 frame of 16.7 ms with CSS backgrounds at
every width, and 33 to 50 ms with patterns at 1920 under a fourfold slowdown and at 3440.

**Each place** is a `<section aria-label>` with `contain: layout paint`, in a frame whose name plate
links to the topic. The hover mark is a pseudo-element whose opacity changes, on a layer of its own;
no script runs on hover. Drawers are links in a row that wraps, so any number fits.

**The phone skin** has one scene from width 0, no slots in step one, and one column: the search,
then the drawers as a list of links. The desk starts at 960. When an instrument gets a narrow size,
the phone gets a slot for it. **The plain skin** of the stack plan is twenty lines in
`FrontPage.test.tsx`: nothing in the product uses it, so it is no module.

## The file map

```
components/skins/skin.ts                        -> lib/plan.ts
components/skins/desk/  index.ts  DeskRoom.tsx  scenes.ts  desk.css  textures/  fonts/
components/skins/phone/ index.ts  PhoneRoom.tsx  phone.css
routes/frontPage/skins.ts                       -> components/skins/desk, phone
```

A skin imports `skin.ts`, `lib/`, the router's `Link` and its own folder, never another skin or an
instrument ([checks](checks.md)). Fonts are the sketch's two display faces, both under the Open Font
License, subset to Latin with the German letters, WOFF2 with `font-display: swap`, the licence
beside.

## How it is extended

- **A new material:** the skin's CSS and the texture files. Nothing else.
- **A new scene, so more instruments at a width:** one entry in `scenes.ts`. The property test of
  [layout.md](layout.md) says whether it keeps every place a narrower scene had.
- **A new skin:** a folder of three files and its CSS, one line in `skins.ts`; it sets every token.
- **A new token:** a name in `TOKENS`, then a value in every skin; the test names each that lacks
  it.

## How it is tested

`skins.test.tsx` renders every scene of each skin in `SKINS` in jsdom with invented topics: the
search, every place and every drawer are there, once, as links in tab order; each skin's CSS sets
every name in `TOKENS`. The look is tested by nobody but the owner. Textures, filters, the smallest
text, sideways scroll and elements are gated as [checks.md](checks.md) says, hover and resize timed.

## How big

Step one, without textures and fonts: `skin.ts` and `tokens.ts` 25 lines, the desk 230 (room 90,
scenes 40, CSS 100), the phone 70, tests 50. Textures stay under 400 KB at 1x: noise tiles of 512 px
come to about 35 to 70 KB each in WebP.

## Questions for the owner

1. **In which language does the texture baker come along?** It is Python with NumPy and Pillow; the
   website is TypeScript, and one language per deployable is a standing constraint. (a) Keep it in
   Python, run by hand, its WebP files committed, never run by the build: no port, the recipe stays,
   nothing of it ships; but a Python file lies in the TypeScript tree. (b) Port it to TypeScript
   with `sharp` as a development dependency: one language, about 100 lines to port, and a native
   package of some 30 MB in every `npm ci`. (c) Commit only the textures and leave the baker in the
   private kit: nothing new, but a material can then be changed only there. **Recommended: (a)**,
   under `web/textures/`: the rule is about what is deployed, and images cross no language boundary.
   The fonts' subsetting is the same question, answered the same way.
