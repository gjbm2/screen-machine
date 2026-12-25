# Solids: what a scene's animals live among, and the touch
**Ready** 12:36, 24 Dec (used and tested, compiled: nothing goes through anything in ten simulated minutes).

`aquarium/service/world/solids.py`. Interface out 24 Dec, 11:10; it changes only by adding.

One `Set` holds every shape of a scene as plain arrays (a NamedTuple: it goes whole, as one argument, into any compiled loop). Metres, the world's own frame, y up,
the front glass at the room's greatest z, water at smaller z. A **room** is one tank (each TV its own), or the whole sea: things in different rooms never meet.

```python
from aquarium.service.world import solids as SO

S = SO.make(
    rooms=[{"box": (x0, x1, y0, y1, z0, z1),      # None for a side that is not there. y1 the water's surface, z1 the front glass, z0 the back
            "air": False,                          # True: air above y1, and a body may come out into it (penguins, terrarium). False: a lid
            "bed": (0.014, 0.070)}],               # height at the front glass and at the back; or None; or {"x0":, "z0":, "cell": m or (x, z), "h": [[...] a row for each z]}
    solids=[{"form": "ellipsoid", "room": 0, "at": (x, y, z), "half": (a, b, c), "turn": (yaw, pitch, roll) or a 3 x 3, "what": 1},
            {"form": "block",     "room": 0, "at": (x, y, z), "half": (a, b, c), "turn": ..., "what": 2},
            {"form": "capsule",   "room": 0, "from": (x, y, z), "to": (x, y, z), "radius": r, "what": 3}],
    moving=108)                                    # how many moving capsules (kelp stems): 0 for none
S.m_a[i], S.m_b[i], S.m_r[i], S.m_v[i]             # a moving capsule's ends, radius and velocity: the scene writes them in place, each tick
```
`turn`: degrees, as a body's own (yaw to the right, nose up, right side up); a matrix's columns are the shape's axes. `what` is the scene's own number for a thing (rock, coral, wood): the part never reads it.

## Asking, inside a compiled loop

`gap, nx, ny, nz, kind, index = SO.nearest(x, y, z, room, S)`: the nearest thing to a point. `gap` metres, **positive clear, negative inside**; `n` the way out of it, a unit vector; `kind`:

| 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|
| `NOTHING` | `GLASS` the front | `BACK` | `END` left or right | `SURFACE` | `BED` | `SOLID`: `index` in `S.c` / `S.what` | `STEM`: `index` in `S.m_a` |

- `SO.nearest_of(x, y, z, room, S, solids_only)`: the same without the box and the surface (1), or all (0).
- `SO.ahead(x, y, z, dx, dy, dz, far, radius, room, S)`: how far a ball of `radius` gets along a unit direction before it touches, at most `far`.
- `SO.floor(x, z, room, S)`: the bed's height under a place.
- From plain Python: `SO.nearest_many(P (n, 3), rooms (n,), S)` gives `gap (n,)`, `way (n, 3)`, `kind (n,)`, `index (n,)`.
- An open surface (`air`) is never answered: it is not a thing. Ask `S.box[room, 3]` for its height.
- An ellipsoid's distance is right at its skin and a little out further off (never by more than its flatness): fit for steering, not for measuring.
- About 0.3 to 1 microsecond a question with 40 solids in the room.

**A loop that calls these must be compiled again when `solids.py` changes, and numba does not see that.** Take the decorator from here: `fast = SO.fast_for(__file__, "solids.py")` (names beside `solids.py`, or paths), then `@fast`.

## The touch

A push on a body's own pieces, newtons, where it meets something: a stiff damped spring at that piece, so it gives force and moment through `swim.Swim.step(push=)`. Never a move. Last and rare, and counted.

```python
T = SO.Touch(pieces, room, half, tall)             # room (B,); half (E,) each piece's half thickness sideways, 0 for one that touches nothing (a fin);
                                                   # tall (E,) its half height along the piece's own up (`b`): a deep body is tried at back, middle and belly
push = T.press(swim, S, dt)                        # (E, 3), fresh each step; a scene adds its own to it, then: swim.step(dt, water=, push=push)
```
- Everything of the `Set`, and the other animals: skin on skin, equal and opposite. Keeping clear is the look-round's work, not this.
- `T.grip` (B,), the scene writes it: 0..1, how hard one that rests has hold of what is under it (a rockfish, a sleeper).
- `T.counts` (B, 9): how often each body began to touch each kind (column 8: another animal). A new touch counts when it has been clear for a quarter of a second. `T.now` (B, 9) bool: touching now. `T.deepest` (B,) metres, the worst so far (a base.World that gives it to `touched_by` starts it again after settling).
- `T.wet` (E,) 0..1: how much of each piece is under the surface. With `air`, what is out of the water has its weight; call `T.thin()` each step after the shape is written, and it has no hold on the water either.
  **For bubbles:** a body's dive is `T.wet` of its pieces going from under 1 to 1; its speed is `swim.xi` then.
- `Touch(..., stiff=120.0, rub=0.5, skin=0.0)`: radians a second; friction, as a share of what presses the two together (glass and the surface are smooth: none), so that what lies on a slope stays there; metres kept between two skins.

A body meets a thing up to one step's way late (12 mm at 1.5 m/s and 120 steps a second): fine while that is less than it is thick. A thin, very fast one needs shorter steps.
What lies on a bed stays where it lies, but a body that rests on its middle nods by about half a degree for ever.

`fins.Bodies` makes `half` and `tall` for its own fish: `T = SO.Touch(b.p, room, b.half, b.tall)`.
