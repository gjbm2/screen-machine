# Moving water: `aquarium/service/world/flow.py`

**Ready** Thu Dec 24 12:18:51 GMT 2026

Begun 24 Dec 2026, 11:25, by the "water" builder of "Aquarium scenes grind planning". Interface settled; it changes only by adding.

One velocity at a point: swell trains with depth, a tide, a steady drift, slow eddies, a pump's gusts. A scene leaves out what it does not have.
Metres, seconds, radians. The world's axes: x right, y up, the scene at z < 0.

## A scene using it

```python
from aquarium.service.world import flow

self.water = flow.Flow(scene["water"], seed)                       # several tanks: flow.Flow([t["water"] for t in tanks], seed, origin=(T, 3))
...
for k in self.water.step(self.t): self.note("pump_gust", -1 - k)   # once a tick; only a scene with gusts needs it
self.swim.step(dt, self.water.at_time(self.t), push)               # what swim.py takes as `water`; a second argument says each piece's tank
return P.pack_state(groups, self.water.params(self.t), ...)        # the message's SURGE block
```

Inside a compiled loop of your own (scalars in, scalars out, inlined):

```python
from aquarium.service.world.flow import at
@njit(cache=True)
def _steer(..., t, F):                       # F = self.water.F
    ux, uy, uz = at(x, y, z, t, k, F)        # k: the tank, 0 when there is one
```

A scene's own change to the water is laid over the answer: `ux * f` (slack water behind an anemone's crown stays in home-reef's own file).

## The numbers (the scene file's `water` block; `Flow` ignores the keys it does not know, so colours and light live in the same block)

| Key | Is |
|---|---|
| `surface`, `bed` | heights of the calm surface and the bed, m. Default 1 and 0 |
| `swell` | list of `[half travel of the water at the surface m, period s, length m, heading, phase]`; heading in degrees from the viewer's right toward the back |
| `tide`, `tide_at_bed` | `[x, z]` m/s at the surface; the share left at the bed, default 0.35 |
| `drift` | `[x, y, z]` m/s, the same at every depth (a tank's circulation) |
| `eddies` | `count`, `speed` (m/s, or `[least, most]`), `size` (m, `[least, most]`, default 0.4 to 1.8), then either `seed`: they go by with the tide; or `period` `[least, most]` s: they stay and swing |
| `gusts` | `speed` m/s, `shape` `[rise, blow, fall]` s, `every` `[least, most]` s, `first` the same for the first one, `from` -1 (left end), 1 (right end) or a direction `[x, y, z]` it comes from, `spread` `[down, up, sideways]` how far its direction strays, `crosses` m/s the front's speed, `front_at` `[x, y, z]` where the front stands when it begins, `shiver` small quick eddies in it as a share of its speed |

The pump's clock is its own random numbers. Nothing knows where a viewer is.

## Everything there is

- `Flow(spec, seed=0, origin=None)`. `.F` the numbers for compiled code: arrays, so `water.F.jet_at[k] = ...` or `water.F.tide[k] = ...` is felt at once.
- `.velocity(P, t, tank=0)` (n, 3) -> (n, 3). `.at_time(t, tank=0)` the same as a function of P. `tank`: a number, or (n,) whole numbers.
- `.full(P, t, tank=0)` -> velocity, acceleration, how far the swell has carried the water from its place of rest, and the part of the velocity that carries things away for good (all but the swell). Each (n, 3).
- `field(P, t, tank, F, vel, acc, moved, slow)`: the same, compiled, into your arrays; an empty (0, 3) one is not worked out.
- `at(x, y, z, t, k, F)` -> ux, uy, uz. `surface(x, z, t, k, F)` -> the height of the surface there (world m) and how fast it rises: for a bird that breaks it, a bubble that reaches it, a fish that breathes.
- `.step(t, now=())` the pump's clock: the tanks whose gust has just begun. `.gust(t, k)` 0..1, how hard it blows.
- `.swell = 0.6`: the breeze's say, as the reef's water has it (it eases the number, not this). 1 is the scene file's.
- `.params(t, clock=None, k=0)`: the wire's SURGE block. Give `clock` (the message's time) if the world's water runs by another time than the message's.
- `trains(spec)`, `whole(period)`: for materials, below.

**Above the calm surface** the water's velocity is the surface's own. There is no water in the air: a body that leaves it asks `surface()` and feels nothing there; that is its own file's to do.

## What Unreal draws by itself

- **The wire carries one train** (the first), and the plug-in works out `omega * time - phase`. `params` gives it that. Two things were wrong in `kelp.py` `surge()` (line 762, 24 Dec): it sent a phase with the time already in it (twice the rate), and the phase of
  the water's speed where the wire wants its place (a quarter turn). Use `params`.
- **A material that needs every train** (plants, specks): `aq_open_water.py` writes them into its text with their depth. Its clock starts again every 3000 s, so each period must go into that a whole number of times or everything jumps once in 50 minutes:
  `flow.whole(7.2)` = 7.19424. `trains` refuses a period that does not fit and says the one that does. Kelp: 7.19424 and 5.10204.
- Eddies and gusts do not reach Unreal by themselves. A plant that must lie over in a gust takes `water.gust(t, k)` as a number of the scene (`set`, path `mpc:<View>.Gust`).

## Good to know

- numba looks only at the file a compiled function is in: after a change to `flow.py`, touch your own file that calls `at`, or it runs the old one.
- Swell is linear theory over a flat bed; near a rock or a wall it does not know that it is there.
- Checks: `aquarium/handover/wip/platform/water/test_flow.py`.
