# Anemones: how to go on (23 Dec, 23:05)

Built and approved offline (two kinds, every tentacle bends for itself, they close and open; the clownfish have a bed to lie in). Committed: `service/world/anemones.py`, its tests,
`tools/{make_anemones,anemone_shape,anemone_clip}.py`, `unreal/Shaders/anemone*.hlsl`, `unreal/Python/aq_anemone.py`. The Unreal hooks are in `aq_materials.py` and `aq_level.py`, uncommitted and never compiled
(a copy: `../look/uncompiled.patch`). Nothing is in the live reef.

**Not in the running code: the hooks in `sim.py`, `runner.py` and `brain.py`.** `python3 hook.py <root>` lays them in; it stops if a line it looks for has changed. On 23 Dec, 23:03, it still fitted a copy of
the live tree. They go into `brain.py` before the reef life builder's changes, and into `runner.py` before Breeze's.

Next: the new reef in Unreal first (it has the anemones' places), `M_Anemone` compiled, then `hook.py`, the world, anemone and night tests, a still and a clip, the cost, publish.
`lay.sh` and `world.py` are helpers whose paths point at the old scratchpad.
