Reviewed at `cf6dffe7ea73`.

**Verdict:** not ready — the choice the plan rests on, "the app reports changes, the server counts with the rule it already has", gives 0 minutes for an unbroken 40-minute video, and the page leaves out Last.fm, which the owner chose for the same job.

**Decisions:**
- The app reports changes and the server counts plays: recorded as open question 1; that the server already has the rule is not so (finding 1).
- Kotlin for both apps: recorded as a leaning, not agreed.
- YouTube on the phone first; no app registered with Spotify: recorded as the owner's, without the ask or their words (finding 4).
- Recording waits per service for that service's own file: written as the owner's, and it is not what they said (finding 4).
- Last.fm no longer brings the plays between two files: silent (finding 3).
- Transport encrypted with a key from pairing, where `docs/03` has HTTPS: silent (finding 8).
- The apps' place in the roadmap: recorded as a leaning, with its options.

**Measured:** +243 lines of prose, no code and no suite touched; the plan states no size and no test-time budget (finding 6). `python scripts/check_docs.py` passes. Correctness has no code to read here; the plan's claims about existing code were run instead.

### 1. architecture · high · `docs/ideas/companion-app.md:54` — the server has no rule that turns changes into plays: PR #59's `_step` takes samples, and changes alone make it lose the videos this app is for
Proof: `_step` (`sources/spotify_poller.py` at `eead825`) closes the play at the last report when two lie over `GAP_MS`, six minutes, apart. Run with "started at 0:00, paused at 40:00" it stores 0.0 minutes; with a report every 30 s, 40.0. It also tells items apart by `uri` alone: of two videos without an address, the second opened after 3 of 20 minutes, only the first exists. `be5fccd` changed "samples" to "changes" and kept the sentence. The rule is on no merged branch either: `docs/02` §2 has it only in #59's diff.
Also: with changes alone, an app the phone has killed looks like a video still playing. ActivityWatch, the plan's own source I, polls every 15 s beside its callbacks.
Fix: the interface also reports "still playing" at a fixed interval, and the page says the server's rule is new, made from `_step`, with title and creator where there is no address. Step 4's pretend capability gets three tests by name: 40 minutes unbroken, killed in the middle, two videos without an address.

### 2. architecture · medium · `docs/ideas/companion-app.md:78` — "a device that reads its own playback sees only itself" is wrong for Spotify, so step 6 as planned logs one play twice
Proof: Spotify's phone app also shows what plays on the account's other devices. Pano Scrobbler (`kawaiiDango/pano-scrobbler` at `46aad8f`, `PlaybackInfoTransforms.android.kt`) drops it by the flag `com.spotify.music.extra.ACTIVE_PLAYBACK_LOCAL == false`, has a setting "Scrobble Spotify playing on other devices", and drops Chromecast sessions the same way. Reported from its code, not tried on a phone.
Fix: every report says whether the playback is local, and the server stores only local ones, with a test that sends one play from two devices. Line 111 and line 115 then say that a speaker's plays may be visible, and step 3's hour with the cable checks it.

### 3. direction · medium · `docs/ideas/companion-app.md:148` — Last.fm, the owner's choice for the plays between two files, is not mentioned, and three sentences are wrong while it stands
Proof: `docs/08` Q-D and ADR-0003's amendment make it "the live tail and the backbone"; asked again on 2026-12-23 the owner kept it ("All of these.", `docs/handoffs/2026-12-23-m1-poll-driver.md`). PR #64 and issue #12 are open and missing from the list. With it, plays on a speaker or a TV are not "missing until the next file" (115), M1's week of listening does not need the app (212), and option C is not "no live recording" (215).
Fix: a row for Last.fm in the table at line 108 and a line for #64 and #12, saying keep or drop with a leaning, as a question to the owner. The answer, and "no app registered with Spotify", go into `docs/08` Q-D, which still has Spotify's API as an optional path. Prose, because no check can know what an owner's answer replaces.

### 4. direction · medium · `docs/ideas/companion-app.md:75` — a rule per service is written as "the owner's rule of 2026-12-23", and it lets YouTube start earlier than the owner said
Proof: the quoted words are "only start live recording from the companion app after the sync", which line 36 reads as Spotify's file, expected around 22 January. Under the rule as written YouTube waits only for its own file, which has arrived; the index row and "Depends on" name the Spotify import. `docs/CLAUDE.md` forbids "a derived reading written as the owner's". The two choices marked as the owner's at lines 101 and 142 quote neither the ask nor the option chosen, which the same rule asks for.
Fix: state the owner's rule in their words, the per-service version as a proposal with a leaning, and quote the two asks. Prose, because a script cannot tell whose sentence it is.

### 5. architecture · medium · `docs/ideas/companion-app.md:174` — the fit with the domain model leaves out what a wrong count and a video without an address need
Proof: (a) nothing says the reported changes are kept. No file corrects seconds watched on YouTube, so without them a mistake "fixed on the server" (56) stays in every play already counted; ADR-0003 rests on recomputing from the stored record. (b) `docs/02` §3 has only the video id as a YouTube item's identity, and the root `CLAUDE.md` forbids merging on a name, so a video known by title has no item until a file names it; only §2 is named for revision. (c) ADR-0003 fixes the order of precedence, and a device has no place in it.
Fix: name all three as changes: the changes go into the observation's `raw`, with a test that recounts a stored play from it; §3 gets a name ref with a stand-in item as Last.fm has, or a null item; the ADR places the device in the precedence.

### 6. weight · medium · `docs/ideas/companion-app.md:21` — the owner is asked to agree to a core, two apps and a third language with no word on what they cost
Proof: "Sized" is unticked and the template's Size section is missing; `docs/ideas/CLAUDE.md:54` asks for "an evening, a weekend, or a month. If you cannot tell, say so". A plan past the tiny bar owes a size estimate and a test-time budget. The status `shaped` also means "Ambiguity resolved", which line 17 denies.
Fix: a Size section with a rough figure for the core with the server's half, for YouTube on the phone, and for the Windows app, and what Kotlin adds to CI. Leave the status `raw` until the owner answers. A check in `scripts/check_docs.py` can hold the second half: `shaped` with that box unticked fails.

### 7. weight · low · `docs/ideas/companion-app.md:103` — Spotify's terms are told again beside their owner, and the copy is already wrong
Proof: `docs/01-data-sources-spotify.md` §6, merged the same day, owns them. Line 113 says of reading the device "Neither page mentions it". §6 says the definition, read literally, covers "a play that a device of the owner's records", that it binds only someone who accepted the terms, and that the User Guidelines, with their AI clause, bind every account. The owner's choice rests on this table.
Fix: line 113 says that in one sentence with a pointer to §6; lines 103 to 106 become "under terms since replaced (§6)". About four lines fewer.

### 8. architecture · low · `docs/ideas/companion-app.md:129` — "encrypted with a key exchanged at pairing" settles a transport of its own in half a sentence
Proof: `docs/03` has every client reach the API over HTTPS through Caddy, and a hand-made scheme beside it is one more thing for both apps and the server to get right. Neither the open questions nor the ADR paragraph (181) names it.
Fix: say HTTPS, and leave how a phone trusts a server on the home network to the ADR.

**Ledger:** `seen Rule told at several sites — docs/ideas/companion-app.md:103`

**Follow-ups**
- `docs/08-open-questions.md` Q-E still gives the store's place as answered, while the caller says it is open again; the plan sends its reader there.

**What carried it:** running PR #59's `_step` on the plan's own inputs, at the moment line 54 said the rule exists: 0 minutes against 40.
