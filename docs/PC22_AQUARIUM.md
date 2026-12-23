# PC22: getting ready for the aquarium

**Done on 23 Dec 2026:** the aquarium runs on PC22 (`aquarium/handover/README.md`). Unreal was copied from the laptop into `<workspace>/engines/UE_5.9` and runs from there; the asset pack arrived and was used. Still open: the Spectre card. Keep this note for the next machine.
Written on the laptop, 23 Dec 2026, for a session on PC22. The owner wants PC22's keys and Unreal set up as part of
the preliminaries when it pulls and merges. Do sections 1 and 2 then; section 3 is what the laptop could not know.

**All aquarium development moved to PC22 on 23 Dec 2026 (owner).** This note sets the machine up. What is built, what is half done
and what to do next is in `aquarium/handover/README.md`: read it after this.

**Nobody has run section 2 from start to finish on an empty machine.** The order comes from the tools and from the
laptop's own workspace. Correct this note where it is wrong. When everything is done, delete it and its line in CLAUDE.md.

## 1. Keys

The laptop's shareable keys are in OneDrive, encrypted: `OneDrive\Private\screen-machine-keys.env.gpg`. They are the
Sketchfab, fanart.tv, Brave, OpenAI and Gemini keys. The owner has the passphrase (it is also on the laptop, in
`~/.config/screen-machine/pc22-transfer.passphrase`).

```
(umask 077; gpg -d -o ~/screen-machine-keys.env /mnt/c/Users/Greg/OneDrive/Private/screen-machine-keys.env.gpg)
python -m smconfig.secrets import ~/screen-machine-keys.env     # adds only what PC22's .env lacks
rm ~/screen-machine-keys.env /mnt/c/Users/Greg/OneDrive/Private/screen-machine-keys.env.gpg
python -m smconfig.secrets check
```

`check` lists the Sketchfab key (`SKETCHFAB_API_TOKEN`) only once finsbury's `aquarium` capability is on. PC22's own
pairings and keys are not in the file and are not touched.

## 2. Unreal and the aquarium

What no tool does:

- **Unreal Engine 5.9.0**, the same version as the laptop. Either copy `C:\Program Files\Epic Games\UE_5.9` from the
  laptop (31 GB; an installed engine is a plain folder, though copying one has not been tried here), or install it from the Epic launcher.
  The launcher's sign-in and licence click are the owner's. After a copy, run `Engine\Extras\Redist\en-us\vc_redist.x64.exe`. The laptop's
  copy is not pristine: a builder overwrote `Engine\Content\Maps\Entry.umap` and repaired it by hand. A copy works, but Verify it once in the launcher if PC22 has one.
- **On Windows:** an NVIDIA driver recent enough for 5.9, and Python 3.12.
- **finsbury's files:** `host.unreal_engine`, `host.aquarium_workspace` and `host.windows_python` in `deployment.yaml`,
  a `services/sm-aquarium.env`, and the `aquarium` capability, which is off. `python -m smconfig check` says what is missing.
  Turn the capability on last.
- **Two venvs:** `~/.venvs/sm-aquarium` (Python 3.12, `aquarium/requirements.txt`) and `~/.venvs/sm-aquarium-bpy`
  (Python 3.13, `aquarium/requirements-bpy.txt`).

Then, from the repo root, each as `~/.venvs/sm-aquarium/bin/python -m aquarium.tools.<name>` (`[bpy]` = the other venv):

| Step | Tool | Notes |
|---|---|---|
| 1. Compiler | `get_compiler` | Microsoft's compiler, unpacked into the workspace. No installer or admin rights |
| 2. Assets | `aquarium-assets.tar` (below), then `tar -xf aquarium-assets.tar -C <workspace>` | About 1 GB: `assets/` without `source/` (the downloads the tools rebuild from), and `scene/`. Skips step 3 |
| 3. Or rebuild them | `fetch_assets`, `assets_scans` [bpy], `make_corals`, `assets_fish`, `assets_sketchfab` [bpy], `make_environment`, `make_portal` [bpy], `reef_mesh`, `layout` | In this order. `assets_sketchfab` needs the key from section 1 |
| 4. Our plug-in | `unreal_build` | About 2 minutes the first time |
| 5. The scene | `unreal_server start`, then `import`, `materials`, `level`, `render --name check`, `stop`; then `publish --no-restart` | The first picture lands in the workspace's `renders/unreal/check/` |
| 6. Go live | `scripts/ctl start aquarium`; restart stream and room; `scripts/deploy-frontend` | The service starts Unreal itself when a screen asks |

**The pack was sent to PC22 on 23 Dec at 18:30, over Tailscale** (not OneDrive: the owner is short of space there). Look in PC22's Windows Downloads
folder for `aquarium-assets.tar` (1,103,923,200 bytes), `aquarium-assets.tar.sha256` (check it: `sha256sum -c`), and `aquarium-compare.tar`: a still and a
clip from the laptop, to hold PC22's first picture against. The laptop reported them sent; nobody has checked they arrived. If they are not there, look for waiting
files (`tailscale file get`), or send again from the laptop, in PowerShell: `& "C:\Program Files\Tailscale\tailscale.exe" file cp
C:\Users\Greg\sm-aquarium\pack\aquarium-assets.tar pc22:`. If the laptop is out of reach, step 3 rebuilds everything.

Don't copy the workspace's `toolchain`, `renders`, `engines` or `fake_*`, or the Unreal project's `Binaries`,
`Intermediate`, `Saved` or `DerivedDataCache`.

The room mode "Aquarium" is only in the laptop's `deployments/laptop/room/modes.json`: give finsbury its own entry, or no button appears on the
Room page. Its lamps and its `hevc-1440p60` profile are the laptop's choice.

It also needs a Spectre card (CLAUDE.md, "This machine"); the ports, 8707 and 8708, are already in `docs/PORTS.md`.

## 3. Not known from the laptop

- **WSL networking mode.** Unreal reaches WSL over 127.0.0.1. That is tested only in NAT mode (`wslinfo --networking-mode`).
- **The TVs' real sizes and positions.** The aquarium's windows are worked out from the room layout (Room map), and from its point "Room centre"; the height of that point, 1.6 m, is a choice, not measured.
- **What the cards can draw: known now.** `docs/AQUARIUM.md` section 6, and the comments in finsbury's `sm-aquarium.env`. The RTX 4060 draws the live picture; the P4000 is slow, but renders stills and clips.
- **finsbury's recorded room fixture** (`room_service/tests/golden/finsbury_*`) is out of date with finsbury's own settings: `test_golden.py` fails for it on the laptop. Record it on PC22 once
  the mode is in: `SM_GOLDEN_RECORD=1 python -m pytest room_service/tests -k "golden and finsbury"`, and read the diff. `test_stream_switches.py::test_in_dir_and_the_shipped_file` also disagrees with
  finsbury's `stream_switches.json` (it expects 60 fps on the TVs and 30 on devtest; the file says 30, 30, 60).
