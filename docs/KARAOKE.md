# Karaoke

Ask for a song by name or link. The machine downloads it, removes the lead vocal, fetches the lyrics, and the screen's
display page plays the backing track with the lyrics over whatever the screen shows (art or live). Built 25 Nov 2026
for the laptop rig (owner: the birthday karaoke on 5 Dec). Capability `karaoke`; on for `laptop` and `finsbury` (PC22, 27 Nov: its Karaoke mode).

## Using it

- **The panel:** `http://<laptop>:5000/karaoke` (over Tailscale, or the same Wi-Fi). Under the queue, one search
  finds songs in the library and on the web as you type (spelling forgiven: "hapy farell" finds Pharrell's Happy), or
  takes a pasted YouTube or Spotify link. Every song row has the same three: **+** puts it at the end of the queue
  (singers pick a song and wait their turn), **▶** plays it now (a song not yet prepared: as soon as it is ready),
  and **…** holds the rest (**Play next** jumps the queue; **Library only** gets it ready for later). An artist's name anywhere
  opens their songs, most popular first. Each song shows its progress: Getting the song, Finding the lyrics,
  Removing the lead vocal, Ready (about a minute). The queue is the singing order; songs already sung are tucked
  away under a line at its top. **Clear** empties the queue (the song playing stays). With nothing playing
  and nothing waiting, a song added plays at once (or as soon as it's ready). The library sorts most popular first (or by title, artist, year, when added) and
  filters by tag (genre, decade). Now playing has Pause/Resume, Restart, Next, Stop, the singer's voice (the lead
  vocal under the backing: Off, Quiet, Full), a nudge for the lyrics' timing, and "Lyrics off? Time them
  carefully" (the careful pass, below; also the wand on a library row).
- **Singers** (the Singers card; owner, 27-28 Nov): tonight's names as chips. A chip's menu: **Their songs** (the
  queue shows only theirs, a chip at its top clears it; a song added meanwhile is theirs without asking who sings),
  **Add photo** (the phone's camera or gallery; shrunk on the phone, kept upright per name in
  `~/.local/state/screen-machine/karaoke/singers/`), **Riffs** and **Remove photo**. The photos show by the names on
  the screens' intro card, up-next banner and rest line, and the singer on now leads the photo scenes' pictures
  (about every 6th, framed on the face the vetting AI finds). A photo goes with its name and with New session.
- **Riffs** (owner, 28 Nov: "commission a few ai photo gen riffs of each singer ... spirit is fun"): each photo gets
  4 of 8 scenes (Wembley, Ronnie Scott's, pop star, Glastonbury, rock star, disco, West End, unplugged), made one at
  a time round the singers by a generation API (docs/API.md), and they join the singer's photo in the photo scenes as
  they come (about 45 s each). Where: `deployments/<id>/generation_api.yaml` (the laptop: PC22's
  `qwen21-edit`, in the photo's own shape, refiner none; finsbury: its own app, keyless); the key:
  `~/.config/screen-machine/generation_api.key` (PC22: Settings > Apps & API keys, scope generate), picked up within
  a minute. The prompt puts the scene first and the likeness after (`routes/karaoke/singer_riffs.py`): extending the
  photo to 16:9 instead kept the photo untouched and only painted round it.
- **Where it plays** (Settings → Screen, Sound): the karaoke screen is any screen that can go live (unset: the first in
  the deployment's default room). Only its display page shows the lyrics; every other screen's page leaves karaoke
  alone. Sound: from that screen's own page (its browser: speakers, HDMI, Bluetooth to a speaker), none, or a Sonos
  room (where the installation has them: the Music page's Play on Sonos rooms). On a Sonos room the Sonos plays a mix
  of the backing track and the guide vocal (child mode's mutes in it) through exactly the Music page's path
  (`routes/karaoke/sonos_out.py` -> piano_render/sonos.py SonosOutput -> room_service; the file served by show_service
  through room_service's LAN door), and the player's clock follows what the room hears (the Sonos's start delay from
  calibration/latency.json, then its own position as it plays). Changing the voice level or child mode mid-song mixes
  again from where the song is. Calibrate is for the screen's own sound only. The picture card on the panel follows
  the same screen.
- **The live picture follows the player** (`routes/karaoke/live_view.py`): a song starting from stopped puts the
  karaoke screen live (the art director picking its scenes), the panel's Stop puts it back to art. The queue running
  out leaves it live (the next singer is choosing); pause, song changes and a Go live / Back to art by hand in between
  are left alone.
- **The output window:** any browser window on `http://localhost:5000/display/vj` plays the backing track and shows
  the lyrics over the screen's art. It takes no input. Any number can be open, or none: the server runs the player.
  Browsers only let a page make sound once it has been clicked or the site is allowed to autoplay, so either click the
  output window once after opening it, allow autoplay for `http://localhost:5000` in the browser's site settings, or
  open it with `tools/karaoke/windows/karaoke-screen.cmd` (Chrome with sound allowed).
- **Speaker delay** (Settings): the whole delay from the player to the room (Bluetooth, a Sonos's buffering); the
  lyrics wait that long. For the lyrics only: the picture and lights follow the live mic's own beat clock.
  **Calibrate** measures it (`routes/karaoke/calibrate.py`): with a song playing it listens to the song for 10 s and
  matches it against the backing track (no pause, nothing extra plays: the best way, the speaker as it is while songs
  play); with nothing playing, every output window plays ten different chirps over a quiet noise bed and the mic times
  each on its own (up to 3 s). An output window opened before a change to the page needs reloading (F5) to chirp.
- **Child mode** (Settings): obvious profanity (`routes/karaoke/profanity.py`: the strong swear words and slurs and
  their forms; damn, hell and crap stay) is served as dashes by the lyrics API itself, so the output window and the
  lyric effects alike get clean words ("you're so ------- special"); the playing song's title and artist too. The
  lead vocal is muted over each such word (its word timing, and anything Whisper heard, padded 80 ms). The
  instrumental isn't touched (backing vocals in it can still carry a word).
- **Each song's start and end:** an intro card (cover, title, artist, writers from MusicBrainz, album and year) over
  a scene fading up, and the song named in the corner as the scene fades out at the end. A song that starts singing
  within 8 s gets silence before its music (`lead_in_s`: the player starts it at a negative position), so its title
  is up at least 8 s before the first line: time for singers to change over.
- **The room mic** (Settings → Room mic and levels, rolled up): it comes on by itself while a song plays (and during a
  calibration), so the art director and the lights hear the room. On the laptop the audio agent runs with `--raw`
  (WASAPI exclusive): Windows' own echo cancelling and noise suppression otherwise removed the speakers' sound and
  key taps from the mic (25 Nov: shared mode -89 dBFS with a song playing; exclusive -55 dBFS with the song in it).
- **Lights follow** (Settings; owner, 1 Dec: a loopback "when testing late at night when you can't just jack up the
  sound"): **The room (mic)**, as always, or **The song itself**: while a karaoke song plays, the lights and the
  screens' sound-reactive pictures hear the song's own audio instead of the room mic, at the moment the room hears it
  (the selected output's delay is taken off), so they dance at any volume. Paused, muted, in the lead-in or with no
  sound output they hear silence, as the room does; with no song on they hear the room. Check its timing in the room
  with `tools/karaoke/evals/loopback_check.py` (below).

## How it works

| Piece | Where |
|---|---|
| API, library, queue, player state | `routes/karaoke/` (`api.py`, `store.py`); state in `~/.local/state/screen-machine/karaoke/` |
| The queue's rules | One list in three parts: the songs sung (`queue[:sung]`), the one that is on, the songs to come. Only `_start`, `_halt`, `_take_out` and the moves in `store.py` change a song's part; the page is told `sung` and never works it out (`src/pages/Karaoke/queueView.ts`). Playing one song moves that one song; songs being prepared keep their place; taking one out takes only it; nothing lands above the top of the songs to come. The rules, their edge cases and random sequences checked against a plain model: `tests/unit/test_karaoke_queue.py` (after a change to the queue: `KARAOKE_QUEUE_SEEDS=20000 pytest tests/unit/test_karaoke_queue.py -k random`) and `node --experimental-strip-types --test src/pages/Karaoke/queueView.test.ts`. |
| Worker (two lanes) | `routes/karaoke/worker.py`: fetching (CPU lane) → separating → lyrics (GPU lane) → ready; how much GPU it takes: `routes/karaoke/pace.py` (below, "Preparing a song") |
| Finding songs | `routes/karaoke/sources.py`: `catalog_search` (iTunes + Deezer at once, YouTube's guesses put the song meant first and correct spelling), `artist_top` (Deezer's top tracks), `song_facts` (genre, year, popularity, cover); LRCLIB lyrics; Spotify track page; yt-dlp |
| The art director | `show_service/karaoke_feed.py`: the karaoke player is a music source like the Music page's (its song, position and length in `ctx.now_playing`): each song's end is armed and fires the director's transition, and a new song gets its own treatment |
| Lights follow the song | `show_service/song_loop.py` (the loopback, below), `KaraokeFeed.loop_state`; its check and calibration step: `tools/karaoke/evals/loopback_check.py` (`smsound/align.py`) |
| Speaker delay | `routes/karaoke/calibrate.py`: chirps from the output windows, timed by show_service's live mic samples (WS `/v1/levels?wave`) |
| Lyrics and alignment | `routes/karaoke/lyrics.py`: LRC → lines; `best_fit`: the upload that fits what is sung, timed to it |
| Hearing the vocal | `tools/karaoke/transcribe.py` (Whisper large-v3-turbo on the lead vocal: every sung word and when). The engine is faster-whisper (CTranslate2) since 1 Dec: 6-15 s a song with start-up and ~2 GB of GPU 0, where openai-whisper took 24-44 s and 3.6-5.6 GB on an idle GPU (60-164 s in real preparations, paced under live TVs). Greedy with the temperature ladder, no voice detector (Silero's drops singing), the language judged from the loudest 30 s (an intro is no guide), seeded so a song is heard the same way each time; paced through `gpu_pace.Pacer` after each CTranslate2 call. openai-whisper stays as the fallback (`SM_KARAOKE_HEAR=whisper` or `--engine whisper`; used by itself if the fast engine fails). Measurements below ("Hearing the vocal: the engines") |
| Word timing | `tools/karaoke/align.py --heard` (MMS_FA: the whole lyrics over the lead vocal at once, by `tools/karaoke/lyric_align.py`, as the careful pass does on every voice; line by line only where no words were heard) |
| The careful pass | `tools/karaoke/refine.py` (every voice out, heard, the whole lyrics placed at once by `tools/karaoke/lyric_align.py`); `worker.refine`. How well it times words: "Measuring the word timing", below |
| Sync eval | `tools/karaoke/evals/sync_eval.py`: a headless display page on a fake clock; sound vs lyrics, and (with a Gemini key) the model's verdict on 10 s clips |
| Room evals (act on the room) | `room_e2e.py` (mode, add, play, screens, mic, stop), `sonos_e2e.py` (the Sonos's controls and lyric sync by mic), `soak_e2e.py` (a session under load: new songs downloaded and prepared while others are sung on both TVs; renderer, TV pages, mic, CPU clock, answer times). All take `--volume`. `scripts/overnight-e2e --at 03:00` books them with every test suite and emails the report |
| Vocal removal | `tools/karaoke/separate.py`, run in the karaoke venv (never in Flask) |
| Display layer | `src/pages/DisplayPage/karaoke/KaraokeLayer.tsx`: Web Audio (backing + vocal at the guide gain), lyrics |
| Song sets | `config/karaoke/sets/*.json`, `tools/karaoke/import_set.py` (below) |
| Control panel | `src/pages/Karaoke/index.tsx` (`fuzzy.ts`: the library's spelling-forgiving match; `RoomMic.tsx`), `src/shared/api/karaoke.ts` |
| Artist pictures | `routes/karaoke/pictures.py`: each song's artists' pictures, found, vetted and kept per artist (below); `src/pages/Karaoke/SongPictures.tsx` hides one |

- **Lights follow the song** (the loopback; `settings.lights_follow` = `song`, default `room`). The beat grid and
  the song's structure already came from the file, but the gate, loudness, onsets, hits and spectrum came from the
  room mic, so a quiet room went flat ("a quiet room for 10 s (gate 0.00)").
  - **An input of its own.** `show_service/song_loop.py` decodes the song's stems (`instrumental.m4a` + `vocals.m4a`
    at the Voice level in force, the mix the Sonos gets) to 48 kHz mono and, on show-rx's 10 ms tick, hands the show
    the block for the time since the last one as the stream `song-loopback`, through the same door as a mic's
    (`Show._hear`: Features, Clock, Rings, the ML feed). The receiver's own blocks are dropped meanwhile, and
    `Show.health()` names the loopback as the active stream. So every consumer follows without knowing: the gate
    and the lamps' pulses, the look engine, the bus's `music.features` / `music.hit` (the renderer's sound inputs),
    the beat tracker, Auto's situations, and the AI listener's clip (the song's, only if its own switch is on).
    The mic, its stored choice and the live levels feed (`/v1/levels`: the room mic check, the e2e tools) are not
    touched; the renderer's scope / FFT overlays read that feed, so they still show the room.
  - **Latency.** The block's samples are the song where the room HEARS it at the block's time:
    `KaraokeFeed.loop_state` = the player's clock less the selected output's delay (`smsound.latency`: a screen's or
    a device's measured delay + trim; a Sonos's clock is already anchored to the room, its `rel_heard_ms` included).
    Silence whenever the room hears nothing of it: the lead-in (position below 0), pause, mute, no sound output, a
    Sonos still being sent to its place (the held clock), past the end. A seek or a re-anchored clock jumps there
    (a move under 30 ms keeps the samples exact). The feed reads Flask once a second: a pause or a stop is followed
    within about 1 s. Off air (no karaoke song on, the music between songs, Stop, the setting on `room`, stems not
    decoded yet): nothing runs and the room is heard exactly as before.
  - **The check, with its calibration step.** `.venv/bin/python -m tools.karaoke.evals.loopback_check [--record]`,
    with a song playing: it only listens (the loopback and the room mic, sample for sample, from the levels feed)
    and says how many ms the room hears the song after (+) or before (-) the loopback has it. 5 s windows, added up
    (a quiet room's window alone is often just under sure; its first reflection ~9 ms behind can win a window), sure
    when the sum is and half the windows agree within 15 ms; within ±30 ms is in time. It reads the song's clock
    twice a second and judges either side of a move apart, and says where each has the song against that clock
    (the stems decoded): the loopback on it means any lag is the output's clock, the lyrics off by the same.
    `--record` adds a sure lag (the clock not moved) to the selected output's stored delay (a screen's or device's
    `trim_ms`, a Sonos's `rel_heard_ms`), so the lyrics, the beat grid and the loopback all move onto the room.
    `GET <show>/api/v1/state` → `song_loop` says whether it is on air; `features.stream` reads `song-loopback` and
    `features.gate` near 1 while it sounds.
  - **Measured** (2 Dec, the drawing-room Sonos at volume 8-10, eight songs): the loopback was on the player's
    clock to 0.1 ms in every window (no lead of its own: the stems decode sample-aligned, the blocks are stamped as
    the mic's are). The room was -13 to +25 ms off that clock under a song's first anchor, but the Sonos driver
    moved the clock back mid-song on its slow reads while the room never moved (one song: +2..+12 ms, then -42 ms
    after a -49 ms move at 35 s, then -200 ms after a -161 ms move at 83 s; another +1 ms, then -59 ms after a
    -59 ms move; the -95..-150 ms first measured came after a -186 ms move at 14 s). Fixed in `sonos_out.py`: an
    edge only after a quick read; a real stall is still seen (a sure bracket that misses the edges) and placed again.
- **The recording:** LRCLIB's artist, title and length choose the YouTube recording (closest length, no covers,
  karaoke, live or sped-up versions), so the lyrics' timings fit. Spotify audio is DRM'd: a Spotify link gives the
  title and artist and the audio comes from YouTube. A YouTube link is used as is.
- **Preparing a song** (1 Dec: nine songs took a mean 217 s each, one after another, the 4th of 4 asked together
  830-887 s). `worker.py` runs two lanes. The **CPU lane** finds the recording, downloads it with every LRCLIB
  upload looked up beside the download, and makes the WAV; then the song waits for the GPU ("waiting its turn to
  remove the lead vocal"). The **GPU lane**, one GPU job at a time (VRAM is tight with both TVs live): the vocal out,
  the lead check, then the words heard and fitted and each word timed, while the two AAC encodes run beside the
  hearing; the song is ready once those are done too (the WAVs go only then: the encodes, the hearing and the word
  timing all read `vocals.wav`). So while one song is on the GPU the next is downloaded and looked up, and reaches the
  GPU the moment the first leaves it. The GPU takes the song whose turn is soonest: queued to sing before Library
  only, in the queue the earlier one, Play now on one being prepared first. A Library-only song on the GPU gives way
  (owner, 2 Dec: a singer's song waited 44 s behind an import's): when a song queued to sing has been fetched and
  waits for the GPU, the Library-only song's tool is stopped, it waits again with its download and finished stages
  kept, and the stage it was in starts over later ("gives way on the GPU to ..." in the log). A song queued to sing is
  never cut short, not even for another. Library
  only songs are fetched at most `AHEAD` (2) ahead of the GPU; a song queued to sing always as soon as it can be.
  The careful pass runs only when no song waits to be prepared, and gives way when one comes; or, where the
  deployment gives it a GPU of its own, in its own lane there (below).
  - **Pace** (`pace.py`, the owner's policy, 27 Nov): flat out when nothing plays live; paced (`PREP_SHARE`) while
    something does; the careful pass at `CAREFUL_SHARE`. "Needed soon" keeps its promise: the song on the GPU and
    each song waiting behind it are laid end to end at the paced speed, and if one with a turn to come
    (`Store.needed_in`) would not be ready 1.2 x that + 20 s before its turn, the song on the GPU goes flat out until
    it is ready ("prepared flat out: ..." in the log); a Library-only song hurries only to clear the way for one. Each
    stage's seconds (flat out and paced) are learnt from every run (`prep_estimates.json` beside the store).
  - **Measuring it:** one log line a song at ready, `karaoke: <id> prep timing <s> s (<s> since asked), <len> s
    song, flat out|paced: find, download, lookups (beside), wav, gpu_wait, separate (share), lead, hear (tool: the
    transcribe tool's own seconds), fit, words, encode (beside), finish`.
- **The vocal:** `mel_band_roformer_karaoke_aufr33_viperx` removes the lead and keeps the backing vocals. Overlap 2 with
  fp16: 31 s for a 3:51 song with the 4K live render running, and the render dropped no frames (25 Nov). Don't run it
  on the CPU: that slowed the render (205 late frames).
- **The lyrics** (25 Nov: Happy's lyrics had nothing to do with its sound). LRCLIB is people's uploads, a dozen
  for a big song, for different edits, and some plain wrong, so none is trusted as it comes: Whisper hears the
  separated lead vocal (`sung.json` beside the song), every upload's words are matched to it in order (the longest
  common run of words, so each chorus goes to its own repeat), the one matching the most sung words wins (at least
  35% of them), and each line starts when it is sung; lines nobody was heard singing go between their neighbours.
  None fits: the lines are what Whisper heard. Then each word is timed and the line starts at its first word:
  the whole lyrics at once over the lead vocal (3 Dec; "Measuring the word timing", below), so a line the fit put
  in the wrong repeat of a chorus goes where its words are (`lyrics.place_at_words`).
  Retry redoes a song through all of it. Lines nobody was heard singing keep the upload's own timing, moved by the
  shift of the heard lines round them (past the last heard line, the median shift of the last five), and a heard
  line far from its neighbours' shift (over 4 s) is a stray match and is placed the same way (27 Nov: Hey Jude's
  four-minute coda is the choir in the backing track, so the lead stem had nothing heard there and the even spread
  squeezed it into half its length). A line the upload's timing puts past the recording's end is left out, not
  piled up at the end. Of the uploads matching at least 97% as many sung words as the best, the one with the
  fewest words nobody sings wins (27 Nov: I Will Survive's album-version upload matched 403 sung words and had 232
  more nobody sings; the single edit's matched 398 with 33). Credit lines ("Written by：...") and the song's own
  name as a line are never lyrics.
- **Lyrics off? The careful pass** (owner, 27 Nov: "a way to refer a song for 2ndary processing -- e.g. more
  carefully time lyrics"). The wand on a library row, or "Lyrics off? Time them carefully" under the playing song,
  refers it (`POST /api/karaoke/songs/<id>/refine`); since 3 Dec every song with timed lyrics is also referred by
  itself the moment it is ready (owner: "in future this won't occur with such frequency for new songs";
  `SM_KARAOKE_AUTO_CAREFUL=0`: only when asked), because the first pass, which hears the lead vocal alone, is far
  less exact ("Measuring the word timing", below). Songs wait their turn, oldest first; one referred as one of
  many (`{bulk: true}`: the whole library timed again) waits behind any referred by itself. It first chooses the upload again (LRCLIB's uploads against
  what was heard, as above), so a song prepared before a better rule gets it. Where the deployment gives it a GPU of
  its own (`host.karaoke_careful_gpu`; PC22: GPU 1, the P4000), it runs in its own lane (`karaoke-careful`) beside
  the first pass, pinned there (`CUDA_VISIBLE_DEVICES`), whenever no stream session renders on that GPU
  (stream_service `GET /api/sessions`: any session not ended or failed, on that GPU by its own `gpu`, else its
  screen's `live.gpu`); a session starting there stops it (SIGTERM, then the whole process group after 3 s; sessions read every second) and it
  waits ("waiting for GPU 1: a screen is live on it") and starts again from the beginning when the GPU is free.
  The setting may list several GPUs (PC22: `[1, 0]`, owner 3 Dec: "throttle it to 70% of gpu and spread it over the
  two gpus"): a lane on each (`karaoke-careful-<gpu>`), a different song on each, each paced to
  `pace.CAREFUL_LANE_SHARE` (0.7) of its GPU. The lane on the first pass's GPU (`host.karaoke_gpu`, else 0) also
  waits for, and gives way to, a song being prepared ("waiting for GPU 0: a song is being prepared on it").
  Elsewhere (one GPU) the worker runs it when no song is waiting to be prepared (a song added meanwhile ends it and
  it waits again). The song stays playable throughout. `tools/karaoke/refine.py`
  sums the two stems back into the song, takes EVERY voice out (the BS-Roformer all-voices model: choir, backing
  and lead), has Whisper hear that (faster-whisper, as `transcribe.py`; `--hear whisper` or
  `SM_KARAOKE_REFINE_HEAR=whisper` for openai-whisper, also used by itself when the fast engine fails), and places the whole lyrics on it at once (`tools/karaoke/lyric_align.py`, "Measuring the word timing" below), so
  every line is placed in order against the others. It replaces the
  lyrics only if, of the lines with real words in them (not "na na na", "yeah"), at least 60% start within 2 s of
  where they were heard (`lyrics.agreement`); else the song says "didn't fit the singing better" and keeps its
  lyrics. The display pages and the renderer's lyric feed take the new timing at once, mid-song too (the song's
  `lyrics_rev`); the speaker-delay nudge for the song goes back to 0. Undo puts the first pass's back
  (`lyrics.first.json`). About 7 min for a 7-minute song with the live render running. Hey Jude, 27 Nov: all 68
  lines placed, 27 of 29 heard lines agree (median 1 s); the coda runs to 7:00, mostly 1-4 s from LRCLIB's upload
  (which isn't exact either), where the first pass had it squeezed into 3:04-5:52.
  Measured 2 Dec on the P4000 (its own lane, flat out, the import running on GPU 0), each stage in seconds:

  | Song (length) | separate (overlap 2 / 1) | hear: openai-whisper / faster-whisper | align | decision, either engine |
  |---|---|---|---|---|
  | 9 to 5 (166 s) | 194 / 100 | 85 / 15 | 10 | kept, 63/63 heard lines agree |
  | Call Me Maybe (195 s) | 233 / 121 | 96 / 18 | 10 | kept, 54/54 |
  | Sex on Fire (203 s) | - / 130 | 119 / 16 | 10 | kept, 21/22 (old) and 24/25 (fast) |

  The line times come from the alignment alone, so both engines place every line identically (and Sex on Fire's
  matched the careful pass made on GPU 0 the day before, to the frame); the hearing only judges them. Overlap 1
  against 2: every line within 0.14 s but one "Mmm" (3.7 s). A whole pass is now ~2.5-3 min a song on the P4000
  (it was ~6 min there with openai-whisper and overlap 2; 190 s on GPU 0 at share 0.1).
- **The player:** one clock on the server (`store.py`): a song, a state, and its position at a server time. Play,
  pause, next and the end of a song (checked twice a second against the song's exact length) all happen there. Each
  display page polls `/api/karaoke/now` and places the sound at the server's position whenever the player moves (a
  new rev: play, seek, next); in between the sound runs on the browser's own clock, re-placed only after a stall of
  more than 1 s. The lyrics follow the sound itself. (25 Nov: chasing the server's clock jumped the audio every few
  seconds: the laptop's WSL clock ran 7.6% slow, the PC22 fault of 11 Oct, fixed the same way:
  docs/KIOSK_INFRASTRUCTURE_NOTES.md §6. `python3 scripts/wsl_clock_check.py` checks it.)

- **The pictures** (owner, 26 Nov: the photo scenes, "publicly-available-from-the-web images of the singer and/or
  band ... cached for any taylor swift track"). A thread (`karaoke-pictures`) works through the playing song's
  artists, then the queue's, then the library's, one artist at a time, and keeps each artist's pictures in
  `~/.local/state/screen-machine/karaoke/pictures/<artist>/` (never a screen's bucket, never in git):
  - from Deezer (the artist's photo), Wikimedia Commons (freely licensed photos: them in concert / live /
    performing first, in the song's year first, so a 1985 song can show 1985) and fanart.tv when `FANARTTV_API_KEY`
    is in `.env` (its free personal key: screen-shaped backgrounds). By catalogue identity, never a loose web image
    search. People only (owner, 26 Nov: "album cover art isn't a very charismatic thing to show ... we need artists
    performing"): performing and the band, at most 5 posed portraits; no covers.
  - Each picture gets one Gemini look (`song_picture` in config/llm.yaml, about $0.001): is it really this artist,
    what kind (performing, the band, a portrait), is it good, how ENGAGING is it on a big screen (appeal: a striking
    moment on stage high, a distant or ordinary snapshot low; under 0.35 not kept), is it fine for a children's
    party (strict: no alcohol as the subject, no gestures, no near-nudity), where are the heads, what era, which
    moods. One that fails is deleted and remembered. Without the AI, only Deezer's own artist photo.
  - Commons serves only its standard thumbnail widths to us without a 10-minute 429, and only slowly: one download
    every 12 s, so an artist's Commons photos arrive over a few minutes; a 429 pauses Commons and the artist is
    finished later.
  - `GET /api/karaoke/songs/<id>/pictures` (the song's artists merged, its era first), `GET
    /api/karaoke/pictures/<artist>/<file>`, `POST .../hide {hidden}`.
  - The renderer reads the playing song's list (`stream_service/lyric_feed.py`) and the photo scenes
    (`song-photos-*` in config/live/scenes.yaml: sketchbook, video wall, cube wall, globe, landscape, echo, pop
    art, framed) only play while it has at least 4 ENGAGING ones (appeal 0.6 and up); then about 40% of the looks
    involve the artist with 10 or more of them (owner: "around 30-50% ... providing the pics are ok"), fewer with a
    handful; verse looks in verses, chorus looks in choruses; the most engaging pictures most often.

- **Video clips** (owner, 26 Nov: "live youtube feed would be fun ... only moving surfaces ... slowed / styled"):
  after an artist's photos, three 30 s silent 720p clips from their concert films on YouTube (yt-dlp fetches only
  that section, ~40 s for all three, in parallel), each checked by three of its frames (the artist on stage, fit
  for children) and its baked-in black bars measured (ffmpeg cropdetect), kept in `<artist>/clips/`. The renderer's
  `song-video-*` looks (`stream_service/plugins/sources/song_video.py`: slowed, frames blended, drifting, with an
  effect on top) play only with the song's clips, and share the artist's share with the photo looks.

- **Duets** (owner, 28 Nov: "detect who sings which line, and show it on the karaoke screen"; routes/karaoke/duet.py,
  the worker's `karaoke-duets` thread). Every ready song once, and again when its lyrics' words change:
  - The AI (`duet` in config/llm.yaml, about $0.007 a song) says whether the recording is a duet, its two voices
    (names; man, woman or child) and each line's part: A (sings first), B, both, backing. A lyric line's own tag
    ("[Elton:]", "Him:", "(Both)") wins over it. It knows the famous duets but gets lines wrong (28 Nov, Ain't No
    Mountain High Enough: a third of them), so it is a prior, never the truth.
  - Only a song it calls a duet is listened to: `tools/karaoke/voices.py` (karaoke venv, CPU, nice 19, ~20-40 s)
    gives each line of the lead stem a speaker embedding (WeSpeaker ResNet34, 26 MB, fetched once into
    `~/.cache/screen-machine/karaoke-models/speaker/`) and a median pitch. Pitch alone fails: Gaga sings Shallow's
    second verse in Cooper's register; the embedding still tells them apart (~0.5 alike within a verse, ~0.15
    across).
  - `decide` (measured against a two-annotator answer key of the 14 test duets, 587 lines:
    `tools/karaoke/evals/duet_eval.py [--redecide] [-v]`, bb, 28 Nov). The lines the AI calls solo split into two
    sounds (2-means on the embeddings, starting from the AI's A and B), and each line is the voice it sounds like:
    the embedding alone is 95% right on solo lines, the AI's own calls 69%. A line nearly as near one voice as the
    other is shown as both. The AI keeps: duet or not, the two names, and its both and backing lines (the lead stem
    carries only the louder of two voices, so the sound can't tell a shared line from a solo one). The names: by
    pitch where the AI says a man and a woman and the voices are 5+ semitones apart (the lower is the man), else
    by the AI's opening solo line (its vote over all its lines named Ain't No Mountain the wrong way round: it had
    82% of them swapped). A is whoever sings first. Shown: 70% right, 25% wrong, 6% plain (was 61 / 27 / 12; the
    AI alone 67 / 33). Most of what is left is the AI's both / solo calls.
  - Two answers: `duet` (it is one: the AI's word, which tags it) and `shown` (its parts are sure enough for the
    screen). 28 Nov, Somethin' Stupid: sung together nearly throughout, so tagged and shown as one voice.
  - The sound of each line is kept (`voices.json`), so a better `decide` judges a song again without asking or
    listening (`duet.redecide`).
  - Kept as `duet.json` beside the song (for the lyrics it was made from); `GET .../lyrics` puts each line's `voice`
    on (and `voices` per word where its brackets are another part's) and `duet: {voices}`. The song's `duet` field
    is what was found; `duet_set` (`POST /api/karaoke/songs/<id>/duet {duet: true | false | null}`, the Karaoke
    page's people button) is a person's word, and wins. Either way the library tags it "Duets".
  - The screen, for a duet only: A's lines on the left, B's on the right, both centred; each part its own colour
    (blue, pink, violet for both), sung as that colour at full brightness. With two or more singers named on the
    queue entry, the name of whoever is up shows over the line where the part changes (the first named takes A).

- **Song sets** (owner, 1 Dec: "a large set (100+) of popular karaoke songs and another set (100+?) of kids popular
  karaoke songs ... prepped overnight with a second pass over lyrics ... properly tagged in the library").
  `config/karaoke/sets/<name>.json`: `{name, tag, sources, songs: [{artist, title, seen_in}]}`, best known first;
  `popular.json` (tag "Karaoke favourites") and `kids.json` (tag "Kids": each song clean enough for a children's
  party without child mode). A song may carry `duration` (seconds): the well-known recording's length, where the
  catalogues' first row is another edit (a film's 93 s cut of Stayin' Alive): that length is what is asked for, so
  the worker finds the lyrics and the recording by it. And `find`: the search text, when its artist and title
  don't find it.
  - **Tags:** a song has its own tags (`own_tags`, `store.tag_song`; `POST /api/karaoke/requests {..., tags}`,
    `POST /api/karaoke/songs/<id>/tags {add, remove}`) beside the ones worked out from its facts; the library shows
    and filters by them all. They stay through a retry, new facts and a merge into the song it turned out to be.
  - **The import:** `tools/karaoke/import_set.py [set ...]` (the app's python; every set when none is named), through
    the running app's API on this machine: each song found as the page's search finds it, asked for as Library only
    (never queued, never played), given its set's tag; a song the library has is only tagged. Two of its songs wait
    to be prepared at a time (`--waiting`): the worker takes a song queued to sing before any Library-only song
    (`store.next_job`), so a singer waits for at most the song the worker is on. Each song
    is referred for the careful pass as soon as it is ready, three waiting at a time (`--refine-waiting`;
    `--no-refine`: none). A failed song
    is retried once. It can be stopped and started again (`~/.local/state/screen-machine/karaoke/import_sets.json`,
    and the library itself); `--until HH:MM` asks for nothing new after that time; `--retry-failed` gives an earlier
    run's failed songs one more go. One line per song (waited, prepared in), also in
    `~/.cache/sm-overnight/karaoke-import.log`, and a report at the end in
    `~/.cache/sm-overnight/karaoke-import-<date>-<time>.txt` (and `.json`).
  - **`--dry-run`** asks for nothing: each song through the search (never another take of it: live, acoustic,
    a cappella), its lyrics looked up on LRCLIB, its length against the length most of LRCLIB's uploads have
    ("LENGTH": give the song a `duration`), and with `--youtube` the recording the worker would take. What it
    resolved to is kept (`import_sets.resolved.json`) and the import asks for exactly that; a song resolved before
    and unchanged in the set isn't searched for again (`--fresh`: search again). `--only TEXT`: just those songs.
    1 Dec: 292 of 292 resolved (popular 172, kids 126, 6 in both), 276 with timed lyrics on LRCLIB, 7 with plain
    ones (the worker times those by ear), 9 already in the library.

## The karaoke venv (per machine)

```
python3 -m venv ~/.venvs/sm-karaoke
~/.venvs/sm-karaoke/bin/pip install torch torchaudio torchvision --index-url https://download.pytorch.org/whl/cu128
~/.venvs/sm-karaoke/bin/pip install "audio-separator[gpu]" audioread "yt-dlp[default]" openai-whisper
~/.venvs/sm-karaoke/bin/pip install --force-reinstall --no-deps torchvision --index-url https://download.pytorch.org/whl/cu128
~/.venvs/sm-karaoke/bin/pip install ctranslate2 huggingface_hub "tokenizers<1" av
~/.venvs/sm-karaoke/bin/pip install --no-deps faster-whisper
```

faster-whisper goes in with `--no-deps`: it asks for `onnxruntime`, which would be installed over the separator's
`onnxruntime-gpu` (the same module). CTranslate2 uses the cuBLAS and cuDNN 9 that torch's cu128 wheels brought
(`nvidia-cublas-cu12`, `nvidia-cudnn-cu12`); `transcribe.py` opens them itself, so nothing is added to the loader's
path. Installed on PC22 1 Dec: faster-whisper 1.2.1, ctranslate2 4.9.1, av 19.0.2 (the tool decodes with ffmpeg:
faster-whisper 1.2.1's own file reader does not work with av 19).

torchvision must come from the cu128 index (PyPI's breaks onnx2torch). The deployment names the venv and yt-dlp's JS
runtime in `deployment.yaml` `host.karaoke_python` and `host.karaoke_js_runtime`. Models are cached in
`~/.cache/screen-machine/karaoke-models/` (the first song downloads it). Keep yt-dlp current
(`pip install -U yt-dlp`): YouTube changes break old versions.

**The careful pass's own GPU** (PC22, 2 Dec). torch's cu128 wheels carry no Pascal kernels (sm_75 and up), so the
Quadro P4000 (sm_61) runs the careful pass from a copy of the venv with torch cu126 (sm_50 to sm_90):

```
cp -a ~/.venvs/sm-karaoke ~/.venvs/sm-karaoke-cu126
~/.venvs/sm-karaoke-cu126/bin/python -m pip install "torch==2.11.0+cu126" "torchaudio==2.11.0+cu126" \
    "torchvision==0.26.0+cu126" --index-url https://download.pytorch.org/whl/cu126 --extra-index-url https://pypi.org/simple
```

(`python -m pip`: the copy's own `pip` script still names the first venv.) `deployment.yaml` `host.karaoke_careful_gpu`
(the CUDA index, or a list: a lane on each; the cu126 copy runs the RTX 4060 too) and `host.karaoke_careful_python`
(that venv) switch the lane on; a deployment without them (one GPU)
keeps the careful pass on the GPU lane. On Pascal the separator runs without autocast and faster-whisper in float32
(Pascal runs float16 far slower than float32).

## Hearing the vocal: the engines (measured 1 Dec, PC22, GPU 0, no screen live)

Whole tool, as the worker runs it (nice 10, flat out), on five kept vocals. "Fit" is `best_fit` on the result:
words matched / share of the heard words matched / share of the lyrics' words matched.

| Song (length) | openai-whisper: seconds, GPU memory, fit | faster-whisper: seconds, GPU memory, fit |
|---|---|---|
| Wannabe (174 s) | 34 s, +3.6 GB, 310 / 0.90 / 0.60 | 12 s, +2.0 GB, 329 / 0.92 / 0.64 |
| I Wanna Dance with Somebody (290 s) | 44 s, +5.4 GB, 299 / 0.86 / 0.77 | 15 s, +2.0 GB, 313 / 0.88 / 0.80 |
| Sex on Fire (203 s) | 69 s (a TV went live), +5.6 GB, 39 / 0.39 / 0.30 (heard as Chinese) | 9 s, +2.0 GB, 74 / 0.60 / 0.57 |
| Mr. Brightside (224 s) | 29 s, +2.5 GB, 270 / 0.97 / 0.96 | 8 s, +1.9 GB, 270 / 0.97 / 0.96 (the same words) |
| Can't Get You Out of My Head (231 s) | 24 s, +5.3 GB, nothing (a near-silent stem) | 6 s, +1.9 GB, nothing |

- Start-up is ~3 s (0.3 s imports, ~2 s model load; ffmpeg decodes the WAV meanwhile), the rest is decoding.
  openai-whisper spends ~3 s importing torch and its time decoding on one CPU core (temperature 0 alone was no
  faster: 27-31 s).
- Tried and dropped: beam 5 (slower, and wrote 120 words nobody sang on one song); temperature 0 alone (loops on a
  chorus, fewer words matched); the Silero voice detector and the batched pipeline that needs it (360 words heard
  became 108 and 57: it takes singing for silence); `int8_float16` weights (+1.1 GB only, but fewer words matched on
  Wannabe: kept as the second choice when float16 can't load); raising a quiet stem's level (nothing more heard).
- Paced at 0.4 (a screen live) Wannabe took 25 s instead of 12 s, the same words.
- Line starts against the fit from the kept hearing: median 0.00-0.23 s. More than 2 s apart: 3 lines in Wannabe's
  opening patter (placed ~2.5 s earlier, by the upload's own spacing from the "I wanna" run the new engine hears at
  12.8 s; not checked by ear), 2 in I Wanna Dance with Somebody's ad-libbed opening, 1 in Sex on Fire ("Taste it",
  now where it is heard), none in Mr. Brightside. openai-whisper itself, run twice, moves 0-2 lines that far.
- What luck decides: Wannabe's first 17 s (a laugh, then fast patter) fails Whisper's own checks at every
  temperature up to 1.0, so what is heard there is one random draw, with either engine: openai-whisper matched
  293-320 of the song's words over three runs, faster-whisper 293-329 over four seeds and 328-357 unseeded (five
  samples a temperature or ten made no difference). The seed (`SEED`) makes it the same draw each time; the opening's
  line starts moved about a second or less between seeds, because unheard lines are placed by the upload's spacing.
  Between seeds the other songs matched 307-315 (I Wanna Dance with Somebody), 72-75 (Sex on Fire) and 270 each
  time (Mr. Brightside); on the first two, a near-identical upload was sometimes the one chosen.

## Measuring the word timing

(Owner, 2 Dec: "lyrics / timing accuracy is not great"; "we need lyrics generally not to drift out in choruses ...
pretty erratic currently esp. in more repetitive segments".)

**The test.** `tools/karaoke/evals/align_eval.py` times the 20 English songs of JamendoLyrics (every word's start
and end labelled by hand; the field's standard test) with the worker's own tools and scores every word: the mean
start error (AAE), the share of words starting within 0.1 s and 0.3 s of the label, the same for ends, and "short"
(the word's highlight ends before half the word is sung). Published systems reach an AAE of about 0.2 s.

```
git clone https://github.com/f90/jamendolyrics ~/.cache/screen-machine/karaoke-eval/jamendolyrics   # once, 783 MB
CUDA_VISIBLE_DEVICES=1 ~/.venvs/sm-karaoke-cu126/bin/python tools/karaoke/evals/align_eval.py --variants careful,first,new
```

The first run separates and hears every song (about an hour on the P4000); stems, hearings and the model's reading
of each song are kept beside the data, so later runs take minutes and need no GPU (`CUDA_VISIBLE_DEVICES=""`).
`--variants` names what to measure (`VARIANTS` in the file: `new` is the careful pass, `prod_h_ends` the same with
the first pass's own lines as the second opinion, as the worker runs it, `careful` the careful pass until 3 Dec,
`first_whole` the first pass, `first` the first pass until 3 Dec, line by line).

**What was wrong** (3 Dec). The careful pass gave the aligner a free "anything" token before every line, for
singing that isn't in the lyrics. Wherever the model read the words poorly (a choir, rap, "whoa oh oh") the free
token was the cheapest explanation of the singing, so lines were squeezed into a few frames or a whole chorus
repeat was skipped: 5% of words landed over 3 s out (up to 48 s), nearly all in repeated sections. In the library,
11% of the careful pass's lines sat over 3 s from the first pass's. Whisper's hearing fails differently (it matches
a line to the wrong repeat when it misses one); where the two agreed (667 of 868 test lines) no line was over 2 s
out.

**What the careful pass does now** (`lyric_align.fuse`):

1. One path over the whole song as before, but singing left out of the lyrics costs (`GAP_PRICE`), and frames
   inside a line cost a little (`LINE_FRAME`), so a line holds together.
2. A line that this first path starts within 1.5 s of where Whisper heard it, or of where the first pass had it,
   is an anchor: the second path must start it within 1 s of there. Nothing between two anchors can drift past
   them, so an error stays inside its own stretch.
3. Between anchors, a line may sit where Whisper heard it or where the first pass had it without cost, and pays
   (up to a cap) the further it strays from both; the sound decides between the two. Each word of an agreed line
   is drawn to where Whisper heard that word.
4. Each word's end is moved to where the voice drops (`refine.word_ends`), so the highlight no longer runs ahead
   of a held note.

5. A repeat the lyrics leave out is written in (`lyric_align.fuse_with_repeats`, `refine.py --repeats`). Many
   uploads write a chorus once where the record sings it three times, so the repeats had no words on the screen
   (Baa Baa Black Sheep: one verse written, two sung). After the alignment, a stretch of at least 8 heard words
   over 5 s that no line covers, three quarters of them the words of a run of the lyrics' lines in order, gets
   copies of those lines, and everything is aligned again. The copies stay only if they land in that stretch and
   the model makes them out there (more strictly when the lead vocal's hearing hasn't the stretch: Whisper can
   make a repeat up over an instrumental). A written-in line is marked `repeat` in `lyrics.json`; a later careful
   pass starts from the upload's own lines again. On the 20 test songs, whose lyrics are complete, it writes
   nothing in.

A song already timed by a careful pass gives its first pass's times (`lyrics.first.json`) as the second opinion,
never its own earlier result (`lyrics.careful_opinion`). The first pass's opinion counts only for a line it heard
or placed by the upload's own time (each line's `by`, from `lyrics.fit_to_sung`; `lyrics.careful_evidence` works it
out for songs prepared before 3 Dec): a line it merely spread between its neighbours is a guess, and taking those
as opinions cost accuracy (0.32 s against 0.25 s).

**Measured** (3 Dec, 5,693 words):

| | AAE | starts within 0.1 s | within 0.3 s | over 3 s out | ends within 0.3 s | short |
|---|---|---|---|---|---|---|
| First pass until 3 Dec (lead stem, line by line) | 1.15 s | 67.5% | 79.2% | 8.0% | 73.5% | 23.6% |
| First pass now (lead stem, the whole lyrics at once) | 0.74 s | 72.3% | 85.2% | 6.0% | 83.5% | 10.3% |
| Careful pass until 3 Dec | 0.64 s | 77.0% | 89.4% | 5.1% | 83.9% | 16.1% |
| Careful pass now | 0.25 s | 81.9% | 95.0% | 0.7% | 92.0% | 4.1% |

No song got worse by more than 0.06 s; the worst got much better (Ridgway 3.7 → 0.24 s, Wordsmith 1.1 → 0.15 s).
The settings were swept and the result is flat round the chosen values. What remains is mostly lines without words
("aw ah aw") and words the model can't read, pressed against their neighbours (Pure Mids: 5 s, the one bad song).
The same alignment over the lead stem alone is clearly worse (74% within 0.1 s), so re-timing a song needs the
whole careful pass, not a quick pass over the stems it has. Six library songs through it (lines starting within 2 s
of where they were heard): Celebration 35 → 44 of 48, Who Let the Dogs Out 34 → 48 of 54, Say My Name 61 → 66 of
76, Toxic 30 → 35 of 38, Saturday Night 10 → 11 of 16, bad guy 43 of 44 both times.

**The first pass** runs the same alignment over the lead vocal (`align.py --heard`), with what Whisper heard there
and the lines the fit placed by the upload's times as the second opinion. The lead vocal lacks what the backing
voices sing, so it stays the rougher of the two (the table), and on the test songs, which have no upload times,
some got worse (a rap, 82% → 68% within 0.3 s) while the worst got much better (5.8 → 0.06 s). On 19 library songs,
with their uploads' times, against the careful pass's timing: lines over 3 s from it 161 → 50 of 912, over 1 s
266 → 106, no song worse (Cha Cha Slide 67 → 0 of 160 lines over 3 s; bad guy 32 → 14 of 47). A song added while
the careful pass's GPU renders a screen keeps this timing until the screen is off.

## Not yet

Spotify albums and playlists. Backing-vocal words in a line ("(Because I'm happy)") are timed against the lead
vocal, which doesn't sing them.
