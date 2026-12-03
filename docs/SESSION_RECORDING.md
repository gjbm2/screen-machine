# Session recording

Owner, 2–3 Dec 2026: record the evening, meaning the room's audio, the piano's MIDI, **and** everything the running app
said and decided, all on one clock. Two uses:

1. **Replay parts of the session wholesale.**
2. **Critique, improve and sharpen the art director** and the rest of the system for next time.

There is deliberately no replay or editing *in the app*. Splitting the evening into pieces and tracks, and judging it, is
done afterwards, with some intelligence (tools, Claude), from these files.

This file is copied into every session folder as `README.md`, so a folder describes itself.

## Where it lives

`~/.local/share/screen-machine/sessions/<id>/` on PC22 (inside WSL). `<id>` is the start time, `YYYYMMDD-HHMMSS`.

| Path | What | Written by |
|---|---|---|
| `<id>.flac` | The room mic, lossless, on the session's timeline. Silence fills the gaps where the mic was off or dropped. Use this one for analysis. | `tools/session_tape/fetch.py` at Stop |
| `<id>.m4a` | The same audio as AAC 160 kbit/s, for listening. | fetch |
| `<id>.mid` | The piano, SMF type 0, 960 PPQ at 120 bpm (1920 ticks = 1 s). Every event as the piano sent it, timed from the session's start. Also listed in the app's Recordings as "Session <date>". | fetch |
| `session.json` | The box's record (start times, audio segments, notes) plus `made` (what fetch made, durations, silence). | box + fetch |
| `raw/` | The box's own files: `midi.jsonl` (`{"t": box monotonic ns, "m": [status, d1, d2]}`) and `session.json`. The raw `.pcm` files are deleted once the FLAC is checked whole. | box, moved here |
| `journal/` | The app's streams (below), `manifest.json`, and `marks.jsonl` (moments someone marked). | `tools/session_tape/journal.py` |
| `config/` | What the app ran with: `start.tar.gz`, `git.diff`, and `modes-<HHMMSS>-<rev>.json` at the start and after every change. | journal |

### How it gets there, and why it survives

- **Audio and MIDI are captured at the source**, on the drawing-room box (`tools/show_sender`, its `Tape`). The house
  network dropped 30–70% of the mic's UDP under load, and a restart of the show service would punch holes in a
  recording made on PC22.
- **The box is only a buffer.** Its audio is written in 10-minute files. Every 3 minutes the show service runs
  `fetch.py --sync`, which moves each finished file to PC22 (rsync deletes it from the box once it has arrived whole)
  and copies the MIDI. At Stop, everything left is moved and the box's folder is removed. The box never holds more
  than about 15 minutes of audio (about 90 MB). Below 5 GB free on the box it stops writing audio and says so; the
  MIDI goes on.
- **The journal** is its own process (nice 5), started by Record session and ended by Stop. If it dies it is started
  again within 20 s; a restart of the show service leaves it running. Every source reconnects by itself, and an
  outage shows as a `journal.gap` line. Files close every 10 minutes and are gzipped, so a crash loses at most about
  a second.
- **On PC22** the sessions sit on the WSL disk, outside git, untouched by deploys and restarts. Nothing deletes them.
  If the disk falls below 20 GB free, the journal pauses its two heavy streams (`bus`, `lights`) and says so.

### Sizes (measured 3 Dec)

| Part | Per hour |
|---|---|
| FLAC, mono 48 kHz (silence costs nothing) | about 60 MB with Sonos at 15 (e2e test); about 150–200 MB with a loud room |
| m4a | about 72 MB |
| Journal, gzipped (the bus is about 90% of it) | about 14 MB (e2e test, music playing) |
| MIDI | under 1 MB |
| Config snapshot | about 0.3 MB per session |

A six-hour evening is about 1.5 GB in all.

**The rendered screen video is not kept.** What made it is kept instead: the scene and transition picks (`screens`),
the director's direction and looks (`bus` `room.direction` / `room.look`), the features it heard, and the presets
(`config/start.tar.gz`). The renderer isn't bit-exact replayable: its seeds are drawn live and it degrades under
load. But "the same scenes, at the same times, with the same inputs" can be rebuilt.

## The journal

Each stream is `journal/<stream>.<NNNN>.jsonl.gz`, one JSON object per line, with `t` first: wall-clock Unix seconds
(ms precision) on PC22. Files run in order (`0001`, `0002`, ...). A stream that had nothing to say has no file.

| Stream | What | Source | Use |
|---|---|---|---|
| `bus` | The show bus, as the director and renderers hear it. `type` is `music.features` (decimated to 10 Hz), `music.clock` and `music.rhythm` (10 Hz: beats, bars, tempo), `music.hit`, `music.harmony`, `music.context` (1 Hz: sections, genre, phase), `music.note*`, `room.direction` (what the director asks of the screens), `room.look` (look changes), `room.why` (1 Hz, its reasoning), `room.event` (section change, build, drop, track change), `music.insight` (the AI listener). `show.state` is left out because `lights` has it. | `ws :8703/v1/show`, role monitor | What the director heard and asked for, beat by beat. |
| `director` | `{"v": <line>}`: every director decision with its music summary (`kind`: look_change, section_look, light_scene, light_effect, move, token (strobe), treatment, song_character, track, drop, appliances, relay, mirror_ball, vibe, nudge, ...). | tail of `~/.local/state/screen-machine/show/director.jsonl` | Critique: what it chose, when and why. |
| `autopilot` | `{"v": <line>}`: Auto's switches, holds, suggestions, failures, with the evidence. | tail of `show/autopilot.jsonl` | Was Auto right? |
| `cues` | `{"v": <line>}`: armed and fired cues. | tail of `show/cues.jsonl` | |
| `listener` | `{"v": <line>}`: the AI listener's verdicts (genre, mood, approach, what's coming), with model, latency and cost. | tail of `show/listener.jsonl` | |
| `llm` | `{"v": <line>}`: every LLM call (task, model, latency, tokens, cost; no prompts). | tail of `llm/ledger.jsonl` | Cost of the evening. |
| `room` | The room service. `type`: `mode.transition` (started / step / done, with source: autopilot, web, ...), `log` (every target someone or something set, and who: `hand_set` from `show` is the director, from `web` a person), `screen.look`, `screen.phase`, `stream`, and `believed`: the room's state as changes only (`changed`: {key: value}; the first one has `full: true`). Keys are `mode.current`, `config.revision`, `screens`, and every device as `<subsystem>.<member>`: `sonos.drawing-room.now_playing` (track and play/pause changes; the position as of each change), `.volume`, `hue.*`, `plug.*`, `blinds.*`, `director.*`, `show.main` (vibe), ... A `journal.config` line names the copy of modes.json saved for each config revision. | `ws :8700/api/v1/events` | When modes changed, what every device did, what music was playing. |
| `screens` | The renderer's events: `session.cue` (scene, transition, cause, reason), `session.upnext`, `session.transition`, `session.fx`, `session.palette`, `session.director`, `session.degrade`, `session.state`. | `ws :8702/api/events` | What was on the TVs. |
| `lights` | The light output as sent, kept when it changed (read at 20 Hz): `out` `dmx-a` (the GigBARs and hazer on the Art-Net node), `hue`, `screens` (the show's own outputs), and `room`: the director's virtual universe as room_service received it (the screens' light colours, and the Hue lamps' channels from 33), with `hue_sent`, what the Hue output actually sent each lamp (xy, brightness after the lamps' dimmer) while it streams. `dmx` is the universe as base64 bytes, channel 1 first. | `GET :8703/api/v1/rig/frame`, `GET :8700/api/v1/dmx` | Replay the lights; check what the rig and the lamps actually did. |
| `situations` | Auto's situations (piano_playing, music_audible, ...), when they change. | `GET :8703/api/v1/situations`, 1 s | |
| `karaoke` | The karaoke player and queue when they change. `player.pos_s` is the position at `player.at`. | `GET :5000/api/karaoke/now`, 1 s | Which songs, who sang. Lyric timing follows from the song's own files. |
| `session` | The recording itself: start and stop, the box's word, syncs, disk warnings. | `GET :8703/api/v1/session`, 10 s | |
| `clocks` | Each input stream's clock (skew, the box's remote time map). | `GET :8703/api/v1/state`, 60 s | Lining the audio up (below). |
| `marks.jsonl` | Moments someone marked: `{"t", "note", "source"}`. Not gzipped. | `POST /show/api/v1/session/mark {"note": "..."}` | "That was great", "lights wrong here". |

`journal/manifest.json` holds the start, the stop, the config snapshot's details (`git_sha`, `git_dirty`, `stack_id`:
the a.d. eval's fingerprint of the show's code and config) and each stream's files, line count and bytes.
`journal/journal.log` is the journal's own stderr.

### Clocks: lining things up

- **Journal lines** use PC22's wall clock.
- **The audio and the MIDI** start at the box's `started_wall_ns` and `started_mono_ns` (`session.json`). The `.mid`
  and the `.flac` both begin at `started_mono_ns`, so they agree with each other exactly.
- **The box's wall clock** is NTP-synced, and on 3 Dec it was about 60 ms off PC22's. To place the audio on the
  journal's clock to better than that, cross-correlate the FLAC's loudness with `bus` `music.features` (the same mic,
  as the show heard it). `clocks` helps if the box's clock drifted.

## Using it later

- **Split the evening:** pieces from MIDI gaps and `room` mode changes (Piano mode = a set), songs from `director`
  `track` / `song_end`, Sonos `now_playing` changes and `karaoke`.
- **Critique the art director:** the `ad-review` skill's timeline (`tools/room/ad_review/timeline.py`) reads the
  director's log; point it at this session's `director` stream for the evening.
- **Re-run the director offline:** `tools/room/ad_eval/replay.py` drives the real director on recorded audio (mono
  float32 48 kHz). Decode the FLAC section, use the config in `config/start.tar.gz` (or check out `git_sha` and apply
  `git.diff`), and seed it.
  - Not yet covered by the replay: the piano's MIDI, the LLM listener (re-inject `listener` as `music.insight`), and
    mode changes and nudges during a song (take them from `room`).
- **Replay the lights wholesale:** send each `lights` `dmx-a` frame to the Art-Net node at its `t`, with the audio from
  the same moment.
