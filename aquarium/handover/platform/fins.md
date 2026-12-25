# Fins: a body that rows and hovers
**Ready** 12:36, 24 Dec (four kinds hold, turn, back, rise, tip and swim; their looks are still being worked on, the interface stands).

`aquarium/service/world/fins.py`. Interface out 24 Dec, 11:12; it changes only by adding.

Fish that hang in the water on their two side fins, turn on the spot, back away, rise and sink level, brake, and hand over to the tail to go anywhere. Many kinds at once, compiled, on `swim.py`:
nothing sets a place or a speed. A kind is **data**; two places take a kind's own function.

```python
from aquarium.service.world import fins as FN, solids as SO

b = FN.Bodies(rows, lengths, X, yaw, seed)            # rows: the scene's species rows in order (each has "count" and "body"); lengths: metres, every animal's (n,)
touch = SO.Touch(b.p, room, b.half, b.tall)
...
for _ in range(2):                                    # 120 steps a second: no fewer
    push = touch.press(b.swim, S, h)
    b.step(h, water, push)                            # water: the current at each body (n, 3), or at each piece (E, 3), an array (flow.velocity), or None
b.X, b.R, b.xi                                        # where the bodies are (swim.py's own arrays), axes as columns right, up, tail
base.write_bodies(rec, at, b.R[who], **b.state(who))  # what the material is told
```

## In: written by the scene (or taken from `life.py`), one line a fish, whenever it likes

| | |
|---|---|
| `want` (n, 3) | the velocity it wants through the water, m/s, world. Slower than its rowing pace it rows; faster, the tail |
| `face` (n,) | the heading it keeps when it goes nowhere, radians: 0 into the tank (-z), + to the viewer's right |
| `stay` (n,) bool | it keeps that heading whatever way it moves: so a `want` behind it is backed, not turned to |
| `tip` (n,) | nose angle while it hovers, radians, + up. Under way the nose follows its path |
| `urgent` (n,) | 0 calm .. 1 frightened: quicker turns, a fast start |
| `coast` (n,) bool | it lets itself glide: no rowing back, no brake |
| `still` (n,) bool | it wants to go nowhere and turn nowhere: its fins go on sculling and keep it upright, `tip` still works |
| `folded` (n,) bool | it rests on something: side fins laid back, tail quiet (added 24 Dec, 11:32: `still` used to mean this) |
| `spread` (n,) | 0..1: side fins held out, to show itself. (It brakes by itself, without this) |

Backing: `stay`, `face` the heading it keeps, and a `want` that points behind it. `b.fwd`, `b.vel` (n, 3): its nose and its speed as it feels them, evened out over a beat: read these in a mind, not `b.R` and `b.xi`, which shake with every stroke.

`b.go_to(place (n, 3), face=None, pace=1.0)`: for a scene or a test without `life.py`: turns a place into `want`, `face`, `stay` (at it, round to it by its fins, or back to it). Ask it every few steps, not once.

## Out

`b.state(who=slice(None))` -> a dict in the platform document's meaning, ready for `write_bodies`: `phase`, `amp` 0..1 (of the kind's `amp_most`), `bend` -1..1 (of its `bend_most`), `pect`, `pamp` 0..1,
`k` (n, 3) left forward, right forward, both up; `x` (n, 2): `x[0]` **half** of (left up less right up), so that left up = `k[2] + x[0]` and right up = `k[2] - x[0]`; `x[1]` the brake, 0..1.
A number of the scene's own beside these (a yawn): `st = b.state(who); st["x"] = np.column_stack([st["x"], yawn[who]])`, and `extra` 3 in the species' row.
`b.controls()` (n, 12): what its reflexes move, for the chatter check; `FN.chatter(log)` the share of steps in which each turns back on itself.
`b.lines()` (n, 17, 3): middle lines in the world. `b.half`, `b.tall`: for `solids.Touch`.

## The blade: one law for the physics and for the drawing

`FN.blade(p, side, forward, up, work, brake, B)` -> `(a, d, f)`: where a side fin is now. The shader draws exactly this from the record. `side`: 0 left, 1 right; `s` below is -1 left, +1 right.

In: `p` = `pect`; `forward` = `k[side]`; `up` = `k[2] + x[0]` (left), `k[2] - x[0]` (right); `work` = `pamp`; `brake` = `x[1]`.
The kind's numbers `B` (material numbers): `swing` 0.6, `back` 0.66, `droop` 0.5, `fold` 1.35 radians, `apart` 0 or 0.5 turns, `power` 0.42.

    smooth(q) = q q (3 - 2 q), q held to 0..1
    p = frac(pect + apart * side)
    m = min(sqrt(forward^2 + up^2), 1)
    line = 0.5 atan2(2 forward up, forward^2 - up^2 + 0.01)                 the line it rows along: 0 fore and aft, a quarter turn up and down
    push = forward cos(line) + up sin(line)                                 how hard along it, with its sign
    wave = p < power ? -cos(pi p / power) : cos(pi (p - power) / (1 - power))     -1 to 1 on the power stroke, and back
    edge = p < .045 ? 1 - smooth(p/.09 + .5) : p > .955 ? 1 - smooth((p-1)/.09 + .5) : smooth((p - power)/.09 + .5)
                                                                            0 face on (the power stroke), 1 edge on (coming back)
    w    = smooth(m / 0.15)                                                 0: it only fans
    fan  = clamp(work - m, 0, 0.3)
    open = smooth(work / 0.25)                                              0: laid back along the flank
    on   = open (1 - brake)
    a = lerp(lerp(fold, back, open), 0.14, brake)         + on swing (1.05 push / sqrt(|push| + 0.1) wave cos(line) - fan cos(2 pi p))
    d = lerp(lerp(0.3 droop, droop, open), -0.2, brake)   + on swing  1.05 push / sqrt(|push| + 0.1) wave sin(line)
    f = on (line + (pi/2) (edge w + 0.5 (1 - w))) - 0.5 brake up
    a held to -0.45 .. 1.5, d to -0.6 .. 1.4

`a` how far it is swept back from straight out, `d` how far it droops, `f` how its face is turned. In the frame of the body where the fin is rooted (x right, y up, z to the tail):

    along the fin, root to tip     e  = ( s cos a cos d,  -sin d,   sin a cos d)
    the way it goes sweeping back  ea = (-s sin a,         0,       cos a)
    ... and sweeping down          ed = (-s cos a sin d,  -cos d,  -sin a sin d)
    its face's normal              n  = cos f ea + sin f ed
    across the blade               c  = n x e        (at rest, f = 0: up on both sides)

A point of the fin `u` along and `v` across: root + e u long + c v wide. (Before 24 Dec no mesh was made for this: put the fin's rest in the mesh straight out, or undo its rest first.)

## A kind's numbers (`row["body"]`; lengths are body lengths, snout to tail tip)

Four whole kinds to copy from: `aquarium/service/tests/fins_kinds.py` (a clownfish, a mbuna, a discus, a ryukin).

| | |
|---|---|
| `outline` | `[[s, top, low, width, soft], ...]` from the snout (0) to the tail's tip (1): height over and under the middle line, whole width, and what the soft fins add to the height |
| `swing`, `wave`, `pivot` | the tail's beat as `swim.Spine` has it: the swing's envelope `[a0, a1, a2]` (a0 + a1 s + a2 s s at `amp` 1), waves of the body's length, the station where its place `X` is |
| `drag`, `cross`, `density`, `edge`, `tail_from` | skin drag; drag of the flank (1); the body's weight against water's (1); the tail's trailing edge (.8); where the tail fin begins (.78) |
| `upright` | how high its float sits over its weight: what turns it back up (.004) |
| `heavy` | the share of its weight that its float does not carry (0) |
| `wings` | `{"at", "area"}`: the pair of fixed fins under it that keeps its back up |
| `soft` | `{"area", "speed", "arm"}`: its soft back and belly fins, which tip it on the spot. `speed`: how fast they wave, lengths a second |
| `side` | the pair that rows: `at` its root from the snout, `up` (- is below the middle line), `long`, `area` (one), `drag` (1.5 to 2.5), and the blade's `swing`, `back`, `droop`, `fold`, `apart`, `power` |
| `does` | the reflex's numbers, below |
| `at_length` | metres: the length these rates are for (left out: the kind's mean). A smaller fish of the kind beats and rows quicker, by the root of the length |

**`back`: keep it near .2.** A blade that rows about straight out turns a fish. One swept 38 degrees back (.66, as all the scenes had it) pushes sideways as hard as it turns, the body drifts, the drag of the drift on its tail
turns it back, and the whole stroke's worth of turning is lost: 6 degrees a second at full effort against 36.

`does`, with what each is when left out. Speeds in lengths a second, turns in radians:

| | |
|---|---|
| `pace` 1.0, `cruise` 1.5, `fastest` 5.0 | the fastest it rows (over .85 of it the tail begins to take over); its ordinary swim; a dart |
| `stride` .55 | lengths a full tail beat carries it: read it off `fins_show.py gait` |
| `turn` 2.5, `snap` 8.0, `settle` 3.0 | its turning rate, calm and frightened; how briskly it closes on a heading (per second), and in `go_to` on a place |
| `flick_amp` 0, `flick_hz` 5, `curl` 1.6, `bend_most` 1.5, `nimble` 8 | a turn on the spot: how hard and how fast its tail beats it round, how far it bends into it per radian still to go, the most it bends, how fast. A stiff fish: small ones |
| `idle_amp` 0, `idle_hz` 2 | the tail of a hovering fish: a clownfish's waddle |
| `amp_most` 1, `ease` .45 | the most its tail swings (`amp` 1 in the record); the swing's share at the slowest swim |
| `row_hz` 4.5, `surge` 2.5, `rise` 2, `roll` 2, `rolling` .25 | the side fins' strokes a second at full effort; the effort per (speed short, of its pace), per (rise short, of half its pace), per radian of roll and per its rate |
| `steep` .75, `arch_most` .12, `lean_most` .35, `pull` 1, `follow` .5 | how steeply it points itself on its way; how far it arches, and its tail fin leans, to do so; how hard its side fins hold it back while its tail beats it round; how much of its way's slope its nose takes while it rows there (0 it stays level, 1 it points where it goes) |
| `own_tail` 0 | 1: its tail is its own code's |

First look at what each control does by itself (row, rise, twist, roll, couple; `fins_show.py gait` for the tail), then at `fins_show.py trial KIND`, then at a strip beside the film. The numbers of `does` only hand out what the body can do.

## A kind's own code

`FN.Bodies(..., own={"ryukin": Ryukin})`: a class with `pairs` (how many pairs of extra pieces it needs), `begin(b, g)` (their sizes) and `shape(b, g, dt)` (where they are now: call your own compiled loop on them), and optionally `blade(b, g, dt)` in
place of the common one; `at`: the station where each pair is rooted. `b.now` is every fish's state, a line a fish. `g.who` its fish (a slice), `g.extra` (m, 2 pairs) the numbers of its pieces, `g.L`; and what the reflex asks of a tail that is the kind's own: `b.turn_ask`, `b.go_ask`, `b.tip_ask` (-1..1, 0..1, -1..1). A worked example: `aquarium/service/tests/fins_kinds.py` (the ryukin's double tail).

## What it does now, and what it does not

Tried by `aquarium/service/tests/test_fins.py` on the four kinds; strips and a film in `<workspace>/assets/platform/fins/` (r1 to r6), made by `aquarium/handover/wip/platform/fins_show.py`.

- It cannot shift itself sideways, as a real fish hardly can: `go_to` stops when its place is within .3 lengths beside it, and lets it drift to .55 before it goes again. Ask for `face` too if it must look a certain way.
- **A mind of your own near a place: keep `face` within .5 radians of the nose, and move it on as the nose comes round.** A heading asked all at once is a beat of the tail: quick, and it carries the fish most of its own length, so a fish
  close beside its place overshoots, turns and overshoots again (about half of the clownfish and mbuna did, for as long as they were watched, until `go_to` was changed at 13:25 on 24 Dec). Asked .5 ahead, its fins alone turn it: a quarter turn
  carries a mbuna .18 lengths and not .76, a clownfish .36 and not .83, and takes 2.2 and 2.8 seconds and not 1.5 and 1.7. A ryukin gains little (.64 and not .80): its tail is its own.
- "On the spot" is not quite: a quarter turn asked all at once carries a clownfish or a mbuna .8 lengths, a ryukin .7, a discus .15.
- A mbuna rolls up to 27 degrees in a hard turn. A dart covers half a length in a fifth of a second; the film's small one covers 1.3.
- **A rowing fish does not lie on its side for a moment, as the film's clownfish do, and a number that lets its fins give way would not make it** (tried 25 Dec, run 5; not built).
  The reflex rights its roll by the side fins (`roll`, `rolling`) and the fixed fins (`wings`), as a tail-swimmer's already does outside a small dead band. A kind number `give`
  (radians of roll the fins let be while it rows) was tried on six clownfish holding a place, turning every 3 s, for 20 s. Still water: the roll stays under 1.3 degrees whatever
  `give` is (nothing rolls a hovering fish). A gusty cross current of 0.04 m/s: 95 in 100 under 2.5 degrees with `give` 0, 4.2 with .3 or .5; the most 7 and 10. Of 0.1 m/s: the
  most 31 degrees with `give` 0, 26 with .5, 22 with .8, 2 % of the time over 15 degrees either way. So the water rolls it a little whether its fins give way or not, and the fins
  are not what keeps it from lying over. A real fish lies over because it means to (to nestle, to show its side, to scull in a corner). In this model that is a want, as `tip`
  is for its nose: an asked roll (`Asked.roll`, the side fins' `lev` aiming at it in place of nought). That is clean, and off unless a mind asks, but it is the mind saying so,
  not the fins and the water; it is left for a scene that wants it to ask for (one more field in `Asked`, one line in `_reflex`, a test).
- The record holds no arch, no lean of the tail fin and no fixed fins (`wings`): they work in the water and are not drawn. They are small.
- Lengths in one kind may differ by a third or so: `quick` scales its rates. For animals of quite another size make another kind.
- Two steps of 1/120 s a tick. Fewer shake.
