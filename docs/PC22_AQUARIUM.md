# PC22: getting ready for the aquarium

Written on the laptop, 23 Dec 2026, for a session on PC22. The owner wants PC22's keys and Unreal set up as part of
the preliminaries when it pulls and merges. Do sections 1 and 2 then; section 3 is what the laptop could not know.

**First check that `aquarium/unreal/` is in your checkout.** If it isn't, the aquarium has not been pushed yet: do
section 1 and the Unreal install, and leave the rest.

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
  The launcher's sign-in and licence click are the owner's. After a copy, run `Engine\Extras\Redist\en-us\vc_redist.x64.exe`.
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
| 2. Assets | copy the workspace's `assets/` (2.2 GB) and `scene/` from the laptop | Quicker than rebuilding, and skips step 3 |
| 3. Or rebuild them | `fetch_assets`, `assets_scans` [bpy], `make_corals`, `assets_fish`, `assets_sketchfab` [bpy], `make_environment`, `make_portal` [bpy], `reef_mesh`, `layout` | In this order. `assets_sketchfab` needs the key from section 1 |
| 4. Our plug-in | `unreal_build` | About 2 minutes the first time |
| 5. The scene | `unreal_server start`, then `import`, `materials`, `level`, `render --name check`, `stop`; then `publish --no-restart` | The first picture lands in the workspace's `renders/unreal/check/` |
| 6. Go live | `scripts/ctl start aquarium`; restart stream and room; `scripts/deploy-frontend` | The service starts Unreal itself when a screen asks |

Don't copy the workspace's `toolchain`, `renders`, `engines` or `fake_*`, or the Unreal project's `Binaries`,
`Intermediate`, `Saved` or `DerivedDataCache`.

It also needs a Spectre card (CLAUDE.md, "This machine"); the ports, 8707 and 8708, are already in `docs/PORTS.md`.

## 3. Not known from the laptop

- **WSL networking mode.** Unreal reaches WSL over 127.0.0.1. That is tested only in NAT mode (`wslinfo --networking-mode`).
- **The TVs' real sizes and positions.** The aquarium's windows are worked out from them, and finsbury's are placeholders.
- **What the cards can draw.** The size, frame rate and resolution in the laptop's `sm-aquarium.env` are its own limits.
  Unreal 5.9 calls the P4000's generation out of support but does not refuse it; nobody has tried it.
