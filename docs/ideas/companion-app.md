---
status: shaped
created: 2026-12-23
updated: 2026-12-23
---

# A companion app for Windows and Android

> One companion app for Constellate, on the owner's PC and phone. It notices what is played and
> sends it to the log. Both versions stand on one common core, which is agreed first; what the app
> can do, and what it looks like on each device, come after.

## Progress

- [x] Captured
- [x] Problem stated — what is actually wrong today
- [ ] Ambiguity resolved — waits on the owner's answers under Open questions
- [x] Approach sketched
- [x] Checked against the [domain model](../02-domain-model.md)
- [ ] Stub or sketch written — the core's interfaces, once its shape is agreed
- [ ] Sized
- [ ] Decision: adopt / park / drop

## The idea

The owner's words, 2026-12-23, in one conversation:

> we will only start live recording from the companion app after the sync

> an actual companion app, that we will plan out for this. The background app for spotify may be
> one of its threads

> plan out both, They will share a common core that we should also align on before building the
> individual capabilities and front ends

(Typing slips corrected.) "The sync" is read here as the first import of Spotify's own history
file, expected around 22 January 2027. That is the coordinator's reading; the owner was told it and
did not object.

## Why it might be worth it

- **Nothing on the PC or the phone records plays today.** Without that, the log is as old as the
  last file a service sent.
- **How long a video was watched is known nowhere.** YouTube's history says what and when, never how
  long. Only something on the device that plays it can see that
  ([`01-data-sources-youtube.md`](../01-data-sources-youtube.md) §3.4).
- **A background program fails silently.** The recorder in PR #59 has no window: when its sign-in
  ends after 180 days, only a log file says so. An app can say it where the owner looks.

## Approach: the core

**The app observes; the server decides.** This is the choice the rest follows from. A capability
reports what it saw: "at 20:14:30 this song was playing, 1:10 in". The server turns those samples
into plays, with the rule it already has (`docs/02` §2, and `_step` in PR #59). So how a play is
counted exists once, in Python, tested, and a mistake in it is fixed on the server without
reinstalling two apps.

The core is what both apps contain, and it knows neither Spotify nor YouTube:

| Part | What it does |
|---|---|
| **Pairing** | Connects a device to Constellate once, by a code the website shows. The device gets its own key, which the website can revoke. It never holds the owner's password. |
| **Capability interface** | The one shape every capability has: start, stop, what it needs from the owner, how it is doing, and the samples it reports. A new one is added without touching the rest. |
| **Runner** | Starts the capabilities, restarts one that fails, and never lets one stop another. |
| **Outbox** | Keeps every sample on the device until the server confirms it. The server being off, or the phone being away, delays the log and loses nothing. Sending twice stores once. |
| **Status** | One short list of states for everything: working, waiting for the server, needs you, off. Both front ends show the same words. |
| **Settings and secrets** | Which capabilities are on. Keys and sign-ins go in the system's own protected storage. |

The server gains the other half: devices and their keys, one endpoint that takes samples from any
device, and a list of devices with when each was last heard.

Two rules belong to the core, because every capability needs them:

- **Recording for a service starts only after its history file has been imported.** The server holds
  that switch, so neither app can start early. This is the owner's rule of 2026-12-23.
- **No play is reported twice.** A device that reads its own playback sees only itself, so the PC
  and the phone both record. Asking Spotify would be different: it reports what the *account* plays,
  on any device, so the server would have to name one recorder.

**One language for both: Kotlin.** The core is written once and both apps include it.

| Option | For | Against |
|---|---|---|
| **Kotlin, shared core and screens** (leaning) | Android's own language, which watching the phone needs in any case. The shared core and the shared screens are both called stable on Android and desktop [A] | A third language in the project. Reading what Windows plays needs a small bridge; unproven |
| Tauri: Rust, with the website's TypeScript for screens | Reuses the website's parts; small on Windows | What runs in the background on Android is Kotlin anyway [B], so the core would be split in two |
| Two separate apps | Each is simplest alone | No common core, which is what the owner asked for |
| The website, installed as an app | Nearly free | A web page cannot see what other apps play, or run all day |

## Approach: the two apps

| | Windows | Android |
|---|---|---|
| **Runs as** | An icon by the clock, started with Windows | A background service with a small permanent notification |
| **Spotify and YouTube** | Reads what Windows says is playing. Windows offers this for other programs' playback [C]; what a browser fills in is to be tried | Reads what Android says is playing: title, creator, length and position, once the owner allows notification access [D]. Whether Spotify and YouTube fill them in is to be tried |
| **Only here** | Hands over the monthly YouTube file from the downloads folder | "Share to Constellate" from any app, for favourites (M2) |
| **Its screen** | Status, switches, "open Constellate" | The same |

**How Spotify is read** is open, and the leaning changed on the day this was written. The first
draft asked Spotify's own interface, as PR #59 does. The owner accepted the policy risk of that on
2026-09-23, under terms that have since been replaced. The ones of 8 December 2026 bind whoever uses
the interface, and forbid keeping "persistent copies" of what comes from it or feeding it to an AI
model; the policy that takes effect on 7 January 2027 forbids analysing it "for any purpose" [H].
The coordinating session on the owner's PC found this.

| | Read what the device says is playing (leaning) | Ask Spotify |
|---|---|---|
| **Needs** | Nothing from Spotify: no app registration, no sign-in to renew | A registered app, and a sign-in every 180 days |
| **Sees** | Only what plays on this PC and this phone | Every device of the account, a speaker or a TV included |
| **Names a song by** | Title and artist, matched to Spotify's file later | Spotify's own identifier |
| **Terms** | Neither page mentions it | What a log and its totals do is what they forbid |

Neither app shows the timeline or the totals. That is the website's, and both apps open it.

**Limits on Android, checked 2026-12-23.** A job that wakes up by itself runs at most every 15
minutes [E], which is too rare to measure a song, so recording needs the permanent service. The
usual type for such a service is stopped after 6 hours a day; the type "special use" has no such
limit [F]. Google is introducing checks on apps installed from outside its store: four countries
from 30 September 2026, the rest "2027 and beyond", with a free account for up to 50 devices [G].

**How the phone reaches the PC.** Constellate has no public address today, and whether it gets one
is open (Q-E). The app should not wait for that: the phone sends when it is on the home Wi-Fi, and
the outbox holds everything until then. The connection is encrypted with a key exchanged at
pairing. A public address later makes the log more prompt and changes nothing in the core.

## Order of work

1. **Import Spotify's file** when it comes. The import (#60) does not depend on any of this.
2. **Agree the core**: this page, then an ADR, because it adds a language and a way in for devices.
3. **Try the three unknowns**, a throwaway test each: does Kotlin on Windows see what a browser
   plays; what do Spotify and YouTube fill in on the owner's phone; does the service survive a night
   on it. A failed test can still change step 2's choice of language.
4. **Build the core** and the server's half, proven with a pretend capability that plays invented
   songs, on both devices.
5. **Windows**, with Spotify.
6. **Android**, with Spotify, then YouTube on both.

## What it changes in work already open

- **PR #59, the Spotify recorder**: how it counts a play is kept and moves behind the new endpoint.
  Running it every five minutes from Windows is replaced. With the leaning above, so are its
  requests to Spotify and its sign-in.
- **PR #62, deleting live plays the file lacks**: not needed before the first import, because
  nothing is recorded before it. Wanted or not, it is decided when a second file is requested.
- **Issue #14**, the scheduled task for that recorder: replaced by the app.

## Open questions

1. **Is this the right core?** Above all "the app observes, the server decides", and Kotlin.
   Leaning: yes to both, with Kotlin confirmed by step 3.
2. **Is home Wi-Fi enough for the phone, to begin with?** Leaning: yes. The log is then a few hours
   late after a day out, and complete.
3. **Does the app read Spotify from the device, or ask Spotify?** Leaning: from the device. What
   plays on a speaker or a TV by itself is then missing until the next file from Spotify.
4. **What else should the app do?** Only recording, the YouTube file and "share" are here. Anything
   more is a capability, and does not change the core.

## Depends on

The first Spotify import; Q-E, where the server runs; Q-F and ADR-0004, which left open how a client
that is no browser signs in ([`08`](../08-open-questions.md)); ADR-0002 and ADR-0003.

## Fit with the domain model

The log's tables do not change. New are a table of devices with their keys, and a cursor per device
as well as per source, because two phones or a phone and a PC report side by side. YouTube or
Spotify seen on a device has a title and a creator but perhaps no identifier; it would be matched to
the service's own file by title and time, as a Last.fm scrobble is to Spotify's. That rule is new
for YouTube and needs a revision of [`02`](../02-domain-model.md) §2. Everything still arrives by
the one ingestion path ([ADR-0003](../adr/0003-the-ingestion-seam.md)).

[ADR-0002](../adr/0002-the-stack.md) says a poller lives in the API's package and names TypeScript
for later clients. The core changes both, so it needs an ADR of its own.

## Where the data would come from

Read 2026-12-23. "Verified" means that the page says so, not that it was tried.

| | Source | What it says | |
|---|---|---|---|
| A | [Kotlin, supported platforms](https://kotlinlang.org/docs/multiplatform/supported-platforms.html) | Kotlin Multiplatform and Compose Multiplatform are "Stable" on Android and desktop | verified |
| B | [Tauri, mobile plugins](https://v2.tauri.app/develop/plugins/develop-mobile/) | Native Android code is added as Kotlin or Java plugins | verified; that the background part must be one is inferred |
| C | [Windows media sessions](https://learn.microsoft.com/en-us/uwp/api/windows.media.control.globalsystemmediatransportcontrolssessionmanager) | Gives "access to playback sessions throughout the system"; names a `globalMediaControl` capability | verified; whether an ordinary desktop program gets it is not |
| D | [Android media sessions](https://developer.android.com/reference/android/media/session/MediaSessionManager) and [metadata](https://developer.android.com/reference/android/media/MediaMetadata) | An app with an enabled notification listener may read them; title, artist, duration and position are defined | verified; no app has to fill them in |
| E | [Android periodic work](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work) | "The minimum repeat interval that can be defined is 15 minutes" | verified |
| F | [Android service limits](https://developer.android.com/develop/background-work/services/fgs/timeout) | 6 hours in 24 for `dataSync` and `mediaProcessing` only | verified |
| G | [Android developer verification](https://developer.android.com/developer-verification) | The dates and the free account quoted above | verified; whether it binds a personal install is not |

| H | [Spotify's developer terms](https://developer.spotify.com/terms) and [policy](https://developer.spotify.com/policy) | "Last Updated: December 8, 2026"; "Effective as of 7 January, 2027". "By using or otherwise accessing the Spotify Platform, you agree". The clauses are quoted above | verified; sections VIII to X and Appendix A of the terms were not read word for word |

[`01-data-sources-spotify.md`](../01-data-sources-spotify.md) §6 reads the terms this replaces,
version 10, and has to be read again against the new ones. That includes its inference that
Spotify's history file falls outside them: both versions define Spotify's content as what comes
through its platform, its service "or by Spotify".

**Not verified:** how the phone's maker treats long-running services; whether YouTube's or
Spotify's terms reach an app that reads the device's own playback information.

## Where it would sit in the roadmap

[`07`](../07-roadmap.md) puts the apps last, as M5, "until M1 has proved the model".

- **A. The core and Spotify on Windows become part of M1**, the rest M5 (leaning). M1 wants a week
  of real listening "with nothing typed", and since the owner's words above that comes from this
  app.
- **B. A milestone of its own, straight after M1.** M1 then needs another way to its week.
- **C. M5 as it stands.** No live recording until the calendar and the recommendations are done.
