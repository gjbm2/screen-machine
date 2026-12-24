# The open ocean: what goes live, and from where (drafts, but for what is said to be in place)

Lines 1 to 7 are those of `../platform/publish-list.md`.

1. **Files.** `open-ocean.yaml` here to `aquarium/exhibits/open-ocean.yaml`. `preset.yaml` here into `stream_service/plugins/sources/aquarium.presets.yaml`. In `stream_service/plugins/sources/aquarium.py` line 370, `"open-ocean"` added to the enum `exhibit`
   (not to `OUTDOOR`: that draws the reef's window edge; not to `DARK`). 
   In place already: `sheet.png`, and the sardine's row in `aquarium/scene/open-ocean.json` (`SM_OpenOcean_Shoal5`, `wpo_cm` 64; five drawn for each of 9,000. If the count ever changes: n = 45,000 / count, rounded, 5 at most; `aq_open_ocean.live()` says in its log which mesh the count asks for).
2. **Tests:** `test_open_ocean_school.py` 10 of 10; `test_scenes.py -k open-ocean` 7 of 8 at 22:52: `test_its_cost` read **6.07 ms** and its limit is 6.0. The same test three times more at 22:55: **5.00, 5.16, 4.98 ms**, all passing (95 in 100 under 7.6 to 8.1). Read on a shared machine; the limit was not touched. So it passes mostly, with little to spare; the row's two fields are not in what the world calculates.
3. **Level:** `/Game/Aquarium/OpenOcean/OpenOcean`, by `aq_open_ocean.live()`. Stills and recordings are built in `OpenOcean/Trial/OpenOcean` and never touch it.
   Its own: `Content/Aquarium/OpenOcean/` (`FishTrial.umap`, `OpenOceanTrial.umap` (a leftover), `Trial/`, `M_OpenOcean_TrialSea`, `*Tape*`, `*Try`, `Seq_*` are my workshop's: harmless, not needed live).
   Read from outside it, all in the live slot already with the same date (looked 20:50): `Mesh/SM_Sea`, `Mesh/SM_Snow`, `MPC_Aquarium`, `BigTank/T_BigTankBlacktip{Colour,Normal,Surf,Wear}`, `BigTank/T_BigTankGrain` (the shark's skin). The map also names `/Game/Aquarium/Reef` (seen in the file; what for is not looked into).
4. **Shaders and log:** the last job, 24-224249-open-ocean (22:43): all live materials, then `live()`: "ready", no FAILED, no shader error in the build session's log (`unreal/session.log`) from there to 22:44. "Missing cached shadermap" shows only when the live engine starts: **not checked, look for it at the first start**.
5. **Shared files changed by me:** none. The scene uses `aq_open_water.py` as mended in af08d846b.
6. **Stills, one per window, and time:** `renders/unreal/ocean_e_north`, `ocean_d_south` (older: olive sharks, families of strays). The card, read on a shared machine: one window as live, on the P4000, 25.6 ms. Two windows on the RTX 4060: not measured.
7. `publish --only Content/Aquarium/OpenOcean`
