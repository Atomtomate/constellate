# The exchange (the message broker app): ideas

Layer 2, 2026-12-27. Ideas and open questions. Nothing here binds until the exchange is designed,
except rows marked as the owner's. Up: [the general design](general.md). Explored detail: [layer
3](explored/exchange.md).

## What the general design asks of it

| Asked | From |
|---|---|
| Apps opt in; an app that is not connected still runs | Decisions 1, 3 |
| Every message has a written spec | Decision 4 |
| An app that reconnects replays what it missed | Decision 3 |

Decided: NATS with JetStream (the owner, 2026-12-27).

## Ideas so far

| Idea | From | Standing |
|---|---|---|
| **Every message gets a sequence number and is stored.** Order and races are settled by that number, the standard log approach. JetStream's streams already number what they store | The owner, 2026-12-27 | The leaning, and it held in a trial with two example apps ([the framework's](https://github.com/Atomtomate/constellate-framework/blob/main/examples/README.md), 2026-12-27). It becomes a rule at the earliest when a real app announces something |
| A project keeps its own changes as a numbered list that others read from the last number they had. The events project has built one ([its pull request #2](https://github.com/Atomtomate/constellate-events/pull/2)); a relay could pass such a list on to the broker | The events project | Fits the leaning above. In the trial the change and its entry in the list are saved together, and the broker takes change n only as message n |
| **First way: every change.** The app keeps a numbered list and announces from it; a reader gets each change once, in order. It needs one writer per stream and a list without gaps | The framework, tried on 2026-12-27 ([its examples](https://github.com/Atomtomate/constellate-framework/blob/main/examples/README.md)) | Works; not decided |
| **Second way: the newest state.** The app keeps only the newest state of each thing, compares it with the broker's at each connection, and sends what differs, deletions included. A reader gets the newest state, not the steps in between. After a restored backup of the app its older data wins at once (the owner, 2026-12-28) | The framework, tried on 2026-12-30 (the same page, which also lists what it does not heal) | Works; not decided. It fits Events, whose list keeps only the newest change of each event |
| NATS's own key-value store in place of a plain stream, for the second way | The framework, tried on 2026-12-30 | Passed the same tests with as much code. It keeps at most 64 versions of a thing |
| Three kinds of message: a query reads, a command changes, an event says something changed | The design session | Likely |
| Ids come from the knowledge base. An app asks all connected apps about an id, and those that know something answer | The owner, 2026-12-27 | Decided (general design, decision 15) |
| Without an answer an app goes on with its personal id, lists it, and gets the permanent one at its start or on a request to sync. It keeps both: the personal id never changes | The owner, 2026-12-27, on the events project's proposal | Decided (general design, decision 16) |
| An app asks for a permanent id only when something outside it first needs to point to the thing | The events project | Likely; a thing nobody points to then never needs one |
| Between apps only the permanent id is used, since nobody else can know what a personal one means | The design session, 2026-12-27 | Likely. It makes every link between two apps wait for the knowledge base; the other way is to send a personal id marked as its app's own |
| A change, and a question that needs a complete answer, go to apps by name, not to "whoever answers" | Review | Likely; beside the row above |
| An alive signal, to tell an app that is switched off from one that knows nothing | The owner, 2026-12-27 | When it is needed, not before |
| "Not connected" is told apart from "nobody answered" | Review | Likely |
| Specs in one catalogue that every participant is tested against | The design session | Format open |
| Pictures and files travel beside the exchange, by reference | Review | Idea |
| Each app has its own broker user, limited to what it may ask | Review | Idea; matters for the projects other people use |
| Per-thing versions, a restore counter, "deleted" markers, an outbox | Reviews | Set aside as overcomplicated for now (the owner). Written down in [layer 3](explored/exchange.md) as one worked-out variant |

## Traps found in review

Cases any design of the exchange should be tried against. They are tests, not requirements.

| Trap | What goes wrong |
|---|---|
| Asking all apps | One that is switched off looks like one that knows nothing, and the result is silently shorter. Harmless for "what is known about this artist", wrong for "all dates" |
| A change is saved but the app stops before announcing it | Nobody ever hears of it |
| A reader was down, or is new | It has missed changes, or all of them |
| A store is restored from a backup, on either side | Old data can look newer than what readers hold. A sequence number alone does not catch it once new writes have caught up with the old numbers, as the events project found with its change list |
| Two changes to one thing at once; a rule that spans two things | Both are applied |
| A reader is stuck on one message | It reports nothing waiting |
| An app that other people use shares the broker | Its users' text reaches the owner's private apps |

## Open questions

| Question | Note |
|---|---|
| Does the log's sequence number cover every trap above, and which are left to an app? | The trials cover three: a change saved but not announced, a reader that was down or is new, and an announcing app restored from a backup (the first way notices and stops, the second repairs). Not covered: two changes at once, a reader that is stuck, asking all apps. Not tested: a reader restored from a backup |
| Is the newest state enough for readers? | Decision 3 speaks of replaying what was missed, which the second way does only for the newest state. For the owner, when the first real app is about to announce something |
| Should every message be kept? | While the leaning is yes, a plain stream and not the key-value store. For the owner, at the same time |
| How long an app waits for answers to a question to all | |
| How the knowledge base finds that a new thing is one it already knows, such as an artist of the collection and a band in Music, and what happens if it finds out later | For the collection the owner decided on 2026-12-23 that a program never guesses that two things are the same ([Q-I](../08-open-questions.md)). Whether that also holds for the list of ids is open; the design session leans to yes: the program may suggest, the owner joins |
| The spec format and its checks | |
| Whether a command may wait for an app that is away, or fails at once | |
| What "an event" carries: a pointer, or the data | A pointer keeps private data out of the log |
| Who creates streams and permissions | One set-up step is the idea |
| Whether a core remains as one more app, holding what belongs to no single app (the links between things) | Open in the general design |
| How projects with a stack of their own reach the broker | |
| Whether an interface that needs an answer at once may also call another project directly over HTTP | The events project proposed it (2026-12-26); decision 3 puts cooperation on the broker |

## What may move up to the general design

The sequence number as part of the contract; how a question to all apps is answered; the three
kinds of message, if they hold.
