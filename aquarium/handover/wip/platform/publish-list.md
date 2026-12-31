# Before one of our scenes is published (agreed with the reef's lead, 24 Dec, 20:55)

One scene at a time. The scene's builder prepares; the keeper puts the shared files in place and hands over; the reef's lead copies, tests, restarts and looks; the keeper does the detailed look.

1. The files in their real places, committed and pushed: `exhibits/<name>.yaml`, `scene/<name>.json`, the world, the preset with its viewpoint. The scene's own tests run on THOSE files, never on a draft. Name the tests and give their numbers.
2. Green: `test_exhibits.py`, `test_service.py`, the `aquarium_source` tests in `stream_service`, and `test_its_cost` for the scene (limit 6 ms).
3. The level saved in its LIVE form by the last Unreal job. Everything it uses is inside `Content/Aquarium/<Name>` (or already published: name it). No job of ours writes there until the lead says the copy is done.
4. Every shader compiled: no "Missing cached shadermap" and no error in the log of a start.
5. No change to shared files (`aq_materials`, `aq_quality`, common `.hlsl`, the plug-in) without naming it to the lead. The reef and the big tank look and run as before.
6. One still for each window, seen as from the room, that we would show the owner, and the graphics time for two windows.
7. Then "copy now" to the lead, with the list for `publish --only`.

Unreal jobs: the scene is named exactly `open-ocean` or `cichlid`; those two go ahead of our others. Processor jobs for these two scenes: `BUILDER_SLOTS="6 5 1 2 3 4" aquarium/tools/builder_cpu.sh ...`
