# A faster start of the engine: the same editor, less of it (24 Dec 2026)

Copy: `C:\Users\Greg\sm-aquarium\unreal\FastStart` (made from Live_b, 24 Dec 09:50). Results, logs and stills in its `bench/`. Not live.

- `bench.sh run <variants> <scenes> [--times n] [--still]`: times starts on the P4000 with a replayed moment of the real reef and big tank. Variants: `variants.json`.
- `before` (318 plug-ins): reef 21.0 s warm. `own` (our plug-in only): reef 14.5 to 14.7 s, big tank 16.8 -> 11.5 s. The pictures agree to within `before`'s own run-to-run difference.
- **Trap: the FIRST start after the plug-in list changes** recompiles 4 engine materials and the global shaders (160 s), and that start drew the reef **without any fog**. From the second on: nothing compiled, right picture.
  The shaders are in the machine-wide cache (Zen), so any copy warms them for all. Publish must never let the owner get that first start.
- The slot's `Config/DefaultInput.ini` names EnhancedInput's classes: without that plug-in the engine trips over them and spends 5 s sending reports. Set to the engine's own (`variants.json`, `-ini:Input`).

## 10:35: what is in
- `slot_lean.py`: what publish would write into a slot (our plug-in only; the editor's translated names off; EnhancedInput's classes replaced). `lead.patch`: publish.py, config.py, __main__.py. Not applied.
- Measured in the engine's log (PC 85 to 97 % busy): plug-ins 6.5 s, translated names 1.0 s, the engine's 1.7 GB cache file 1.0 s (`-DDC=(ZenLocal)`), 14 settings one a frame 0.3 s.
- Tried and left out: `-nogpucrashdebugging`, `-noraytracing` (nothing measurable; the second cannot be judged on the P4000). Engine self-tests 0.3 s, landscape tools 0.4 s, shader source hashing 1.2 s: no switch in the source.
- `-ini:` on the command line makes the engine keep a second copy of its settings: write the slot's Config instead.
- Still to do: before/after three times in turns for both scenes, stills, a change of scene and two windows under the short list.
