# How the hub works: a plan

Second draft, 2026-12-27, by the design session. It replaces the plan for the desk as the hub.
**Proposals, not decisions**, unless a row says it is the owner's. It starts from the workspaces
design (B), at the owner's word, and with an open mind: any of it may change. It says how the hub
behaves, not how it looks. The points are settled with the owner one at a time.

It is meant for the hub's page in the shared design on `main`, which leaves the choice of the stage
to these sessions. It was made from three separate plans, which two reviewers then tried to break.

## Where it starts from

The owner has three working designs from other sessions:

| Design | What decides what is seen | Opening a program |
|---|---|---|
| A, the desk | The owner orders a queue; what does not fit is a drawer | On a workbench: two side by side, three on an ultrawide |
| B, workspaces | The owner groups programs, such as those for one evening | In movable windows |
| C, relay | One pinned entry; what connects to it follows by itself | One at a time, the pin stays |

What the owner said about them (2026-12-26, paraphrased): A has a character of its own, C suits the
widest range of topics, but B comes closest to what a hub should be, though it could be more
distinctive. The next design joins their strengths, keeps B's application-like desk, and keeps
practical form apart from aesthetics.

| Given | From |
|---|---|
| Separate programs, each able to run alone | The owner, 2026-12-26 and 2026-12-27 |
| Started from the hub, programs run inside it and use the hub's frontend | The owner, 2026-12-27 |
| Whether the owner arranges things or the hub does is open, and the plan has to allow both | The owner, 2026-12-27 |
| Topics are very different; it must be clear what can be opened | The owner, 2026-12-23 and 2026-12-24 |
| Only showing what the owner put in themselves seems a bit pointless | The owner, 2026-12-24 |
| What connects topics is an idea to keep, and perhaps improve later | The owner, 2026-12-24 |

## What the hub is for

Only what needs more than one program. The rest stays with the program, or with Windows.

1. **Bring back a group** of programs, each where it was left.
2. **One search** across the programs.
3. **One look at what is due or new**: dates from Events, news from each program.

If loose windows and a browser do this as well, the hub is not worth building. Each step below is
judged by that.

## A workspace

```
 Game night                                   [ find or go to … ]
┌───────────────┬───────────────┬───────────────┐
│ Campaign      │ Events        │ Contacts      │
│               │               │               │
│  the program  │  the program  │  the program  │
│  itself       │  itself       │  itself       │
└───────────────┴───────────────┴───────────────┘
 [Campaign] [Events: unsaved] [Contacts] | [Music: stopped, 21:14]
```

A group of programs with a name. The hub draws the frame, the row below and the search; what is
inside a frame belongs to the program. In the row, what is in view stands left of the bar and what
is not in view right of it. The workspace, Campaign and the states are invented.

## The points

| # | Point | Proposal | Taken from | Settled |
|---|---|---|---|---|
| 1 | Looking something up during something else | Two actions. *Looking* opens it in one loose place, which the next look reuses, and leaves the workspace as it was. *Adding* puts it into the workspace. A program with unsaved text is never sent to another entry or replaced by a look | new | the owner, 2026-12-28: what was looked up goes away again unless it is added; the details: no |
| 2 | Saving a workspace | Not needed: it stays as it was left. Only how it is now, and one step before, is kept, never what was done or when | B, without its Save, which lost layouts | no |
| 3 | Arranging | Side by side in the owner's order, as many as fit, the rest as one line each. When there is no room, a newly opened program takes the place of the one farthest from the one in use, which becomes a line and keeps running. Free windows, as in B, are the alternative. To be tried before it is chosen | A's workbench; B | no |
| 4 | What a program looks like inside | Itself, in the hub's frame, with the hub's colours. A topic may bring a front page of its own, which is then a program like any other | the owner's word on running inside, as this session reads it | no |
| 5 | A program made for the web, such as the board game tracker | Known by its name and address at first, and opened in the browser. Showing it inside the hub is tried early, since both existing game programs are of this kind | B's card | no |
| 6 | A program that is starting, stopped or not there | Its frame says so in words, with the time of what was last known, and offers to start it again, instead of a blank frame. A program that hangs is not covered, see the end | new; B showed a blank one | no |
| 7 | Search | It asks the running programs, names those it did not reach, and offers to start one. A result can be looked at or added | B | no |
| 8 | Dates and people | Dates come from Events alone, which gathers the dates of the others (the owner, 2026-12-26). People come from Contacts | B | dates: the owner; the rest: no |
| 9 | Typed text that is not saved | The program keeps it as a draft, so a crash loses nothing. Asking before closing is only the second net | the board game tracker | no |
| 10 | The start | After the PC starts: what is due or new, then the workspaces. If the hub was only hidden: where it was | new | no |

### What the hub does by itself

- It updates lines and states.
- When it starts, it starts the programs the owner marked for that, and shows what was last known,
  with its time, until they answer.
- When the owner opens something or makes the hub smaller, it makes room as in point 3.

Nothing else: it closes and reorders nothing, and moves nothing on a timer. Anything added to this
list later is a decision of its own.

### What a program has to offer

A name and a way to open it. To run inside the hub it also starts and stops without a window of its
own, and says how narrow it can get. Everything else is added one at a time, when a real program
needs it: a line of news, opening at one entry, an answer to a search, a small instrument.

## The direction for later: what belongs to this

C's idea, and the session's best answer to what could make B more distinctive. Beside the program
in front, a list shows what the others found out about the same thing and what it is linked to: for
a concert, the band's new album, or how long ago the friend who comes along was last spoken to. It
leads with what the programs found out, not with what the owner typed.

It waits for four things that do not exist yet: shared ids from the knowledge base, a place that
keeps the links (nobody knows by itself which band plays, or who comes along), a second program that
can answer, and a way to ask. Until then it can only be tried as a sketch, and a sketch with
invented answers looks richer than the first real one will.

## If another design is chosen later

| Then | What changes | What stays |
|---|---|---|
| The desk | The start shows instruments in the owner's order, and drawers for the rest | Everything but point 10 |
| The relay | One program at a time, and the list of what belongs together becomes the way to move. Not possible before that list exists | Points 4 to 9 |
| Free windows | A workspace also keeps positions and sizes, and the frames are built in another way | Everything but point 3 |
| The hub arranges by itself | Point 3 and the list of what it does by itself | The rest |

## Steps, each small enough to stop after

| Step | What | What it answers |
|---|---|---|
| 0 | A plain sketch to click, with grey boxes and invented content: looking against adding, and side by side against free windows | Points 1 to 3, on the owner's own screen |
| 1 | A hub window with Events inside, and the board game tracker beside it or, as a trial, inside. It remembers which programs, their order and their widths, and says when one has stopped | Whether running inside feels right, and whether a web program can |
| 2 | Drafts, and only one copy of a program at a time | Whether it can be trusted with work |
| 3 | The start: the dates from Events, and which programs start along | Whether opening the hub first is worth it |
| 4 | A second program inside, workspaces with names, and the search | Whether the hub is worth having: it cannot be told sooner |

Step 0 is made (2026-12-28): one page with the same programs in both arrangements, and a look that
lies on top without moving anything. The owner opened it on the phone, where its layout was broken,
and found no design in it at all (2026-12-30): grey boxes do not help them judge. The choice of the
arrangement is still open. Testing it showed two things a real hub needs as well: what is in view
has to be remembered, not worked out anew at each click, and one step back must leave alone what
was chosen inside a program since.

Step 1 waits for the Events program for the PC, which is still being built on a branch. It cannot
yet start without a window of its own, so the hub needs a small connecting piece for it.

## Weak spots

- Today only one program could run inside. Everything about several is a guess until step 4.
- What the start shows that the owner does not already know is still unclear.
- Side by side with a row below may look plainer than B. The character has to come from the look and
  from the later list, not from this plan.
- Nothing was tried on Windows or on a large screen with its real scaling.

## Found on the way, for the hub's own project

| Found | Note |
|---|---|
| Two programs that each carry the framework as a submodule cannot be built into one hub from source: the build refuses two copies at the same path | Tried twice in a small build. It works when both use one shared copy. The first hub is not affected, since Events does not use the framework yet |
| In one process, a program that hangs also stops the hub, and cannot be ended from it | One process is enough to begin with; to be decided before a third program runs inside |
| What the hub draws over a program with a drawing area of its own is hidden behind it | It needs a small window of its own. Tried on Linux only |
| The hub has no project yet | Where its code lives is the owner's to say, before step 1 |
| How programs on the PC reach the server is open | Already an open question on the hub's page |
