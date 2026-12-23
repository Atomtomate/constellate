---
status: parked
created: 2026-12-23
updated: 2026-12-23
---

# A companion app for Windows and Android

> **Parked on 2026-12-23, the day it was written.** Asked to agree on the core, the owner turned
> the approach down: Constellate is to gather what they choose themselves, with their own reviews,
> notes and details, and not to record what they do by itself. The services' history files stay, only
> to choose from; nothing records what is played. This file comes back only if recording does.
>
> The plan was: one app on the owner's PC and phone that notices what is played and sends it to the
> log, both versions on one common core.

## Progress

- [x] Captured
- [x] Problem stated — what is actually wrong today
- [x] Ambiguity resolved — the owner does not want what it was for
- [x] Approach sketched
- [x] Checked against the [domain model](../02-domain-model.md)
- [ ] Stub or sketch written — the core's interfaces, once its shape is agreed
- [ ] Sized
- [x] Decision: parked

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

## If it comes back

The one review of this page
([report](https://github.com/Atomtomate/constellate/blob/06c8477/docs/reviews/main-qw1egv/pr-review.md))
found it not ready. These come before any core is agreed:

- **The server has no rule for changes yet.** `_step` in PR #59 needs a sample every few minutes:
  given only "started" and "paused 40 minutes later" it stores nothing. The app would also have to
  report "still playing" at a fixed interval, and the rule would have to be written.
- **A phone also shows what Spotify plays on the account's other devices** (seen in another app's
  code, not tried). Each report would have to say whether the sound comes from this device.
- **Last.fm is left out**, which the owner had chosen for the plays between two files (#64, #12).
- **When recording may start** is written per service. The owner said "after the sync", which was
  read as Spotify's file alone.
- **Three changes to the domain model are missing**: keeping the reported changes, so that a wrong
  count can be redone; what a video without an address is stored as; and where a device stands
  among the sources that see one play.
- **No size and no cost** is given for a core, two apps and a third language.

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
reports what changed and when: started, paused, jumped, went on, at another speed, each with the
position, the length and what the player allows at that moment. The server turns those changes into
plays, with the rule it already has (`docs/02` §2, and `_step` in PR #59, which itself asks Spotify
nothing). So how a play is counted exists once, in Python, tested, and a mistake in it is fixed
on the server without reinstalling two apps. What the player allows is sent because it may tell an
advertisement from the video around it.

The core is what both apps contain, and it knows neither Spotify nor YouTube:

| Part | What it does |
|---|---|
| **Pairing** | Connects a device to Constellate once, by a code the website shows. The device gets its own key, which the website can revoke. It never holds the owner's password. |
| **Capability interface** | The one shape every capability has: start, stop, what it needs from the owner, how it is doing, and the changes it reports. A new one is added without touching the rest. |
| **Runner** | Starts the capabilities, restarts one that fails, and never lets one stop another. |
| **Outbox** | Keeps every change on the device until the server confirms it. The server being off, or the phone being away, delays the log and loses nothing. Sending twice stores once. |
| **Status** | One short list of states for everything: working, waiting for the server, needs you, off. Both front ends show the same words. |
| **Settings and secrets** | Which capabilities are on. Keys and sign-ins go in the system's own protected storage. |

The server gains the other half: devices and their keys, one endpoint that takes changes from any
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
| **YouTube** | Title, channel, position and length, as the browser reports them to Windows [C]. Measured by others in Edge; Chrome shares the code | The same, once the owner allows notification access [D]. Measured by others; no video address, Shorts not recognisable, ads not marked |
| **Spotify** | Title and artist. Windows has no place for a track's address [C] | The track's own address as well, by several people's measurements [D] |
| **Only here** | Hands over the monthly YouTube file from the downloads folder | "Share to Constellate" from any app, for favourites (M2) |
| **Its screen** | Status, switches, "open Constellate" | The same |

**Spotify is read from the device, and Constellate registers no app with Spotify** *(the owner,
2026-12-23)*. The first draft asked Spotify's own interface, as PR #59 does. The owner had accepted
the policy risk of that on 2026-09-23, under terms that have since been replaced. The ones of 8
December 2026 bind whoever uses the interface, and forbid keeping "persistent copies" of what comes
from it or feeding it to an AI model; the policy that takes effect on 7 January 2027 forbids
analysing it "for any purpose" [H].

| | Read what the device says is playing (chosen) | Ask Spotify |
|---|---|---|
| **Needs** | Nothing from Spotify: no app registration, no sign-in to renew | A registered app, and a sign-in every 180 days |
| **Sees** | Only what plays on this PC and this phone | Every device of the account, a speaker or a TV included |
| **Names a song by** | Spotify's own identifier on the phone; title and artist on the PC, matched to Spotify's file later | Spotify's own identifier |
| **Terms** | Bind only who accepted them, as [`01`](../01-data-sources-spotify.md) §6 reads them | What a log and its totals do is what they forbid |

What plays on a speaker or a TV by itself is therefore missing until the next file from Spotify.

Neither app shows the timeline or the totals. That is the website's, and both apps open it.

**Limits on Android, checked 2026-12-23.** A job that wakes up by itself runs at most every 15
minutes [E], which is too rare to measure a song, so recording needs the permanent service. The
usual type for such a service is stopped after 6 hours a day; the type "special use" has no such
limit [F]. The app is installed by cable from the PC: Google blocks an app with notification access
that comes from a browser or a file manager "in select markets", and an install by cable is exempt
from its registration of app makers [G].

**How the phone reaches the server.** Where Constellate runs is being decided (Q-E). On a machine
that is always on, the phone sends as things happen. On the owner's PC it sends when it is on the
home Wi-Fi and the PC runs. The outbox holds everything until then, so the core is the same in both
cases, and the connection is HTTPS, as for every client.

## Order of work

1. **Import Spotify's file** when it comes. The import (#60) does not depend on any of this.
2. **Agree the core**: this page, then an ADR, because it adds a language and a way in for devices.
3. **See what the phone really gives.** A week with ActivityWatch, a free app that already writes
   down what other apps play and for how long [I]. Nothing of it enters the log. It cannot show
   ads, Shorts or casting, so an hour with the phone on the cable follows. On Windows, one
   throwaway test: does Kotlin see what the browser plays. That app comes last, but a failed test
   can still change step 2's choice of language.
4. **Build the core** and the server's half, proven with a pretend capability that plays invented
   songs.
5. **YouTube on the phone** *(the device chosen by the owner, 2026-12-23)*. YouTube before Spotify,
   because Spotify's own file brings every song with its exact time, and only the app can see how
   long a video was watched. One device before two, so that the first is in use while the second is
   built.
6. **Spotify on the phone, then the Windows app.**

## What it changes in work already open

- **PR #59, the Spotify recorder**: how it counts a play is kept and moves behind the new endpoint.
  Running it every five minutes from Windows is replaced, and so are its requests to Spotify and
  its sign-in.
- **PR #62, deleting live plays the file lacks**: not needed before the first import, because
  nothing is recorded before it. Wanted or not, it is decided when a second file is requested.
- **Issue #14**, the scheduled task for that recorder: replaced by the app.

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
| C | [Windows media sessions](https://learn.microsoft.com/en-us/uwp/api/windows.media.control.globalsystemmediatransportcontrolssessionmanager), [Chromium's code](https://chromium.googlesource.com/chromium/src/+/refs/heads/main/components/system_media_controls/win/system_media_controls_win.cc), [a measurement in Edge](https://github.com/HeiligerHoly/LyricHub/blob/HEAD/docs/en/spike-browser.md) | Gives "access to playback sessions throughout the system"; Chromium sends title, artist, album and position; Edge gives YouTube's channel as the artist | API and code verified, the measurement reported; whether an ordinary desktop program gets the `globalMediaControl` capability is not |
| D | [Android media sessions](https://developer.android.com/reference/android/media/session/MediaSessionManager); measurements of [Spotify](https://github.com/yassinsolim/soundalike/blob/HEAD/android/README.md) and [YouTube](https://github.com/avi12/sb-companion/blob/HEAD/docs/RESEARCH.md) | An app with an enabled notification listener may read them. Spotify gives `spotify:track:…`; YouTube gives "no MEDIA_ID / MEDIA_URI" | the API verified, both measurements reported; one page of 2020 says otherwise of Spotify |
| E | [Android periodic work](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started/define-work) | "The minimum repeat interval that can be defined is 15 minutes" | verified |
| F | [Android service limits](https://developer.android.com/develop/background-work/services/fgs/timeout) | 6 hours in 24 for `dataSync` and `mediaProcessing` only | verified |
| G | [Play Protect](https://developers.google.com/android/play-protect/warning-dev-guidance), [developer verification](https://developer.android.com/developer-verification/guides/faq) | "will automatically block the installation"; "Apps installed using ADB won't require verification" | verified; whether Germany is among the markets is not |
| H | [Spotify's developer terms](https://developer.spotify.com/terms) and [policy](https://developer.spotify.com/policy) | "Last Updated: December 8, 2026"; "Effective as of 7 January, 2027". "By using or otherwise accessing the Spotify Platform, you agree". The clauses are quoted above | verified; sections VIII to X and Appendix A of the terms were not read word for word |
| I | [ActivityWatch's code](https://github.com/ActivityWatch/aw-android/blob/master/mobile/src/main/java/net/activitywatch/android/watcher/MediaWatcher.kt), [its releases](https://github.com/ActivityWatch/aw-android/releases) | Records app, title, artist, album and state since 0.14.0. With two players at once the times can be wrong up to 0.14.3. "All data stays on-device" | verified; Android's own backup is not ruled out |

[`01-data-sources-spotify.md`](../01-data-sources-spotify.md) §6 compares the old terms with the
new, clause by clause, and infers that they bind only somebody who registers an app.

**Not verified:** how the phone's maker treats long-running services; whether YouTube's or
Spotify's terms reach an app that reads the device's own playback information; ads in the middle of
a video, and casting. Nothing has been tried on the owner's phone or PC.

## Where it would sit in the roadmap

[`07`](../07-roadmap.md) puts the apps last, as M5, "until M1 has proved the model".

- **A. The core and the phone's recording become part of M1**, the rest M5 (leaning). M1 wants a
  week of real listening "with nothing typed", and since the owner's words above that comes from
  this app.
- **B. A milestone of its own, straight after M1.** M1 then needs another way to its week.
- **C. M5 as it stands.** No live recording until the calendar and the recommendations are done.
