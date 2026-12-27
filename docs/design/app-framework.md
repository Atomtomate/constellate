# The app framework and shared library: ideas

Layer 2, 2026-12-27. Ideas and open questions. Nothing here binds until this part is designed,
except rows marked as the owner's. Up: [the general design](general.md). Explored detail: [layer
3](explored/app-framework.md).

## What it is

Two things in one place (the owner, 2026-12-27):

| It provides | Meaning |
|---|---|
| **A common app structure** | An app built on it gets its structure ready-made: four places, running under one of three thread models (levels of separation) |
| **Shared code** | What every app would otherwise write again: the contract for importers first, then the broker code |

It is a framework for apps, not only a collection of functions. Since 2026-12-27 it has a repository
of its own, [`constellate-framework`](https://github.com/Atomtomate/constellate-framework), whose
session also works out [the exchange](exchange.md).

## The app structure

```
   UI  ⇄  core logic  ⇄  database
               ⇅
            message  ⇄  broker, HTTP
```

| Place | Holds |
|---|---|
| Message | Everything that comes from or goes to the outside: the broker, HTTP |
| Database | The app's store |
| Core logic | The app's rules |
| UI | The interface, if the app has one |

| Level of separation | The four places run as | Suits |
|---|---|---|
| Modules | Separate modules calling each other directly | A small tool, a headless helper |
| Coroutines | Separate coroutine contexts on a shared pool | Most apps |
| Threads | A thread each | A large app |

## How binding it is

| Point | Standing |
|---|---|
| The framework is the default way an app is built | The owner, 2026-12-27 |
| It fixes the places and the thread models, not how an app writes its logic inside them | The design session's reading of "little imposed structure" |
| An app may be built differently; it then still follows the exchange's written specs | The owner, 2026-12-27 |
| The framework changes when designing an app brings a better idea | The owner, 2026-12-27 |

## How an app takes it in

As a submodule pinned to a commit, built along with the app by Gradle's `includeBuild`. Each app
moves to a newer version when it chooses (the owner, 2026-12-27). The steps are in the framework's
[`ROLE.md`](https://github.com/Atomtomate/constellate-framework/blob/main/ROLE.md#offers).

## Shared code, ideas so far

| Idea | Standing |
|---|---|
| [The contract for importers](https://github.com/Atomtomate/constellate-framework/blob/main/importer/src/main/kotlin/constellate/framework/Importer.kt): what brings things in from a source, and what it promises the app | Built, and still in work: the owner approved it on 2026-12-27 and expects the first real importers to change it |
| A broker client that connects in the background; a stand-in for running alone; a stand-in for tests without a broker | Likely |
| Storage helpers, described more closely than the rest since every app has a store | To be designed; an existing solution is preferred to an invented one |
| HTTP helpers, for the apps that use HTTP | Idea |
| Interface helpers, for apps with a Kotlin interface | Idea |
| Taken module by module, so a headless app pulls in no interface code | Likely |
| The thread model as a start-up choice, so an app could move from one to the next without a rewrite | Idea (the design session) |

## Traps found in review

| Trap | What goes wrong |
|---|---|
| Apps compiled together into the hub | They must use one version of the parts they share |
| A project in another language (Python, Node) cannot use a Kotlin framework | The written specs must be enough on their own |
| A database call blocks its thread | Under the modules model a slow statement holds up the rest of that app |
| One thread for the core logic | It does not by itself keep two half-done commands apart |
| The toolkits (HTTP server, broker client, drawing) run their own threads | The framework hands work over from them; it cannot replace them |

## Ruled out

| Idea | Why |
|---|---|
| A queue that handles an app's rules one at a time | Too much imposed structure (the owner, 2026-12-27) |

## Open questions

| Question | Note |
|---|---|
| Whether an app on another Kotlin version than the framework's can take it in | Tried with a small app on the same version only |
| Where the message specs are kept | The design session recommends this repository, not the framework, since apps in other languages need them too |
| How the hub gets one version of the parts the docked apps share | Each app pins its own |
| How closely storage is described | |
| What the framework guarantees under each thread model, and what stays the app's care | To be worked out with the first app |
