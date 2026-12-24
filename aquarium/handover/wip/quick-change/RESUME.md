# Quick scene change: the running engine opens the other level

24 Dec. Written in a scratch copy; the files it touches are the same in HEAD 818ae1d11, where the apply checks were last made.
**The C++ has never been compiled. Nothing here has run with Unreal or against the live service.** The Python has run: tests and a rehearsal with the stand-in engine, below. "est." = not measured.

## What is here

| File | What |
|---|---|
| `1-quick-change.patch` | The change: plug-in op `map`, supervisor state CHANGING, the service's side, the stand-in engine, tests, `aquarium/tools/change_memory.py` |
| `2-roster-epoch.patch` | On top of 1, small: each world the service makes gets the next roster number (1, 2, 3 ...), so the roster after a change has a number the engine has not seen. Touches `world/runner.py` (five lines; default 1, so every other caller is as before) |
| `rehearse.py` | The whole service on spare ports with the stand-in engine and a world with no animals, changed back and forth by `change_memory`. Needs both patches |

`git apply 1-quick-change.patch && git apply 2-roster-epoch.patch` at the repo root. Each passes `git apply --check` (2 after 1) on three clean exports of HEAD: as it is, with speed's 8 and 3 applied first, and with speed's 1 to 5 and 8 applied first (6 and 7 do not go on after 5 by themselves, as speed's note says). 2 can be left out. `SMView.cpp` is not touched. `SMSubsystem.cpp` gets five small additions (an include, two lines in `Begin`, a block in `Tick` after the quit block, a branch in `Handle` after `quit`, three lines at the end of `Stats`); none is next to a line patch 8 changes. The memory reading is a new file pair, `SMMemory.h/.cpp`, to stay out of `SMEncoder.cpp`.

The two halves can go live in either order: a new service with an old plug-in is told `no such op 'map'` and stops and starts as today (tested); an old service never asks.

## What it does

One new control op: `{"op": "map", "map": "/Game/Aquarium/BigTank"}`. The plug-in answers yes or no at once. Yes means: this link ends, and the next one comes from that level. 0.25 s after its yes it calls `GEngine->SetClientTravel(World, "<map>?quiet", TRAVEL_Absolute)`. Nothing else in the plug-in is new: the level's end runs `USMSubsystem::Deinitialize` (the code that runs at exit today) and the new level's subsystem begins as at a start, with the same `-SMRun`.

So the links, views and encoders are **opened again**, not kept. The service already knows how to tell a new link everything; that path is reused whole.

## Order of events in a change

1. A viewer asks for another scene. 1.5 s later (as now) `_change`. It goes the quick way if this engine is set up and its control link is up, nothing is missing for the new scene, `--change-s` is not 0, this engine has not said `no such op`, and the quick way is not off.
2. Supervisor: LIVE or IDLE -> CHANGING. Viewers of the new scene are told `{"state": "starting", "why": "changing the scene", "eta_s": n}` (n: what the last quick change took; 5 the first time). Viewers of the other scene are told "another screen is showing ...", as now. No socket closes. From here no frame of the old scene is passed on and the old level is told nothing more (not even asked for a key frame).
3. The world child is swapped at once (old stopped, new started), as now.
4. `map` is asked. The plug-in checks that the level exists and is not the one open, says yes, and 0.25 s later starts the travel.
5. Engine, next tick, inside `LoadMap`: the old world is torn down. `Deinitialize`: views and encoders closed, render commands flushed, encoders waited for (5 s, else the process ends, exit 3, as now), both links closed. Then the engine's own `TrimMemory()` (while `Engine.DelayTrimMemoryDuringMapLoadMode` is 0, its default; we do not set it): a full garbage collection, then render and RHI flushes that free what the collection released. Then its check that the old world is really gone. Only then the new level is loaded.
6. The new level's subsystem begins on its first tick. It logs `level N of this engine: <map>, X MB on the card` and opens control and state links.
7. Service: the old control link going is expected while CHANGING (no 10 s link clock). On the new one it asks `stats` and checks `map` is the wanted level, then sends what a start sends: quality cvars, species of the new world, `get` of what the level was built with, daylight, breeze, the sets; then `view_open` for each watched screen. The state link is new, so the roster goes first.
8. The first frame of the new level -> LIVE. The hub gives it a new epoch, so viewers get `live` and a key frame. `engine.last_change_s` in the status has the time from 2 to here.

## When it does not work (your point 6)

| What happens | What the service does |
|---|---|
| `no such op 'map'` (plug-in built before this) | stop and start, as today. That engine is not asked again; the next one is |
| any other no (`no level ...`, `already in ...`), or no answer in 5 s | stop and start. The reason is in `engine.problems.map` |
| the yes is lost because the link went first | taken as a yes |
| the engine comes back in another level (a failed load opens the project's default, the reef) | seen by `stats.map`; terminate and start |
| no picture `--change-s` (45) after the change began | quit if its link is up, else terminate; then start |
| the engine's process ends while changing | the next one starts at once, with the new scene |

None of these counts as an engine failure (no back-off). The last two are quick faults: `engine.quick_fault` says how; two in a row turn the quick way off until the service restarts (`engine.quick_off` says why) and one change that reaches its picture clears the count. `--change-s 0` in `AQUARIUM_ARGS`: never the quick way.

The first draw of a new material: before the first picture the only clock is `--change-s`, 45 s. After it, `FIRST_GAP_S` applies again for the first 60 s, as after a start (it is 120 s in HEAD, not 17). Tested.

## Your seven points

1. This folder. Nothing was compiled, restarted or published; the working tree's own files were not edited.
2. Above: both orders checked. With patch 8 in, the viewport client keeps its `Shared` target across levels; it is in the transient package and holds nothing of a level.
3. Opened again. The viewer's socket is never touched, and it gets no frame between the change and the new level's first frame, so it keeps its last picture (stream_service shows the new scene's poster through black, as now; that side is unchanged and was not run). `?quiet` stops the engine drawing a loading frame. There is no extra hold for a "good" frame: the first frame is passed on, as after a start.
4. Species, settings, daylight, breeze and views are sent again and "built with" is asked again, because the service treats the new link as a new engine (tested, including that the reef's own settings do not follow to the other scene). The roster is sent before any state. With patch 2 it carries a new number; without it the number is 1 again, which is still safe because the new level's state link starts with no roster. The world child is swapped as now.
5. The engine does it in this order by itself (step 5). To read it: next section.
6. Above.
7. `test_supervisor.py`: 11 new tests (16 cases) against its stand-in process, and the random-events test now also changes scene. `test_service.py`: 9 new (10 with patch 2), one of them over a real link with `aquarium/tools/fake_engine.py`, which now plays `map` (`--map-s`, `--no-map`, `--map-lost`, `--map-fails`). `rehearse.py` runs the fake engine as the service's real child.

## Reading the memory after five changes

    ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.change_memory            # 5 times there and back, 20 s to settle each

It joins as a viewer of one scene, then the other, each time asking later than anyone, so **it changes what every aquarium screen shows** while it runs. For each change it prints the way (quick or start), seconds to the picture, the engine's pid, how many levels this process has opened, **engine MB** (`stats.vram_mb`: what the engine's process holds on its card, from DXGI) and **card MB** (`nvidia-smi`, every card, other programs included). At the end, per scene: first figure, last figure, and the growth from the second visit on. A scene's worth of growth per round means the old level is not let go.

The same figures without the tool: `engine.stats.vram_mb`, `.map`, `.maps` in `/api/v1/status`, and two lines in the engine's log per change: `opening <map> in this engine, X MB on the card` (before) and `level N of this engine: <map>, X MB on the card` (after the load, before species and views).

If the old level is held by something, the engine says so itself in step 5: `LogLoad: Error: Some previously active worlds or related objects were not cleaned up by garbage collection!` with the chain of references, and with garbage elimination on (the default) it then ends the process. The service would start the next engine with the new scene at once.

## Tests run

Through `aquarium/tools/bigtank_cpu.sh --sim`, from the scratch copy:

- Patch 1: `test_service.py test_supervisor.py test_link.py test_hub.py`: **156 passed** (87 s on a loaded machine).
- Patches 1 and 2: `test_service.py`: **27 passed** (43 s), with the real world runner and its child once (a world with no animals, `tests/tiny_world.py`).
- `rehearse.py`, both patches, three runs, all **PASS**: as it is (4 changes: one engine process, 4 quick changes, levels 1 to 5, no failure); `--no-map` and `--map-fails` (5 starts each, no failure, no quick fault).
  Its seconds (9 to 14 a quick change) are the stand-in's own: it reads a 120 MB loop from the Windows disk for every view. They say nothing about Unreal.
- Not run: the rest of `aquarium/service/tests` (the worlds' own tests; nothing they import is changed except `runner.py`'s new argument, default 1).

The test over the real link and the rehearsal run on the real clock, with 60 to 90 s limits; a machine with no CPU to spare could fail them for that alone.

## Engine calls, and where each was read (5.9 source under `engines/UE_5.9/Engine/Source`)

| Call | Read in |
|---|---|
| `void UEngine::SetClientTravel(UWorld* InWorld, const TCHAR* NextURL, ETravelType InTravelType)` | `Runtime/Engine/Classes/Engine/Engine.h:3490`; body `Private/UnrealEngine.cpp:14991` (sets `TravelURL`, taken up by the next tick) |
| `enum ETravelType : int { TRAVEL_Absolute, ... }` | `Runtime/Engine/Classes/Engine/EngineBaseTypes.h:768` |
| the next tick: `UGameEngine::Tick` -> `TickWorldTravel` -> `Browse` -> `LoadMap` | `Private/GameEngine.cpp:1897`, `Private/UnrealEngine.cpp:15351`, `:15202`, `:15491` |
| `quiet` option: no loading frame | `Private/UnrealEngine.cpp:15598` |
| the old world's subsystems end inside `CleanupWorld` | `Private/World.cpp:6488` |
| `UEngine::TrimMemory()`: `CollectGarbage`, then `ImmediateFlush(FlushRHIThread)`, `ReleaseVirtualTexturePendingResources()`, `ImmediateFlush(FlushRHIThreadFlushResources)` | `Private/UnrealEngine.cpp:16129` |
| the check that the old world is gone, fatal with garbage elimination | `Private/UnrealEngine.cpp:16823` to `:16845` |
| `static bool FPackageName::DoesPackageExist(const FString& LongPackageName, FString* OutFilename = nullptr, bool InAllowTextFormats = true)` | `Runtime/CoreUObject/Public/Misc/PackageName.h:451` |
| `UPackage* UObjectBaseUtility::GetOutermost() const` (then `GetName()`) | `Runtime/CoreUObject/Public/UObject/UObjectBaseUtility.h:520` |
| `FJsonObject::TryGetStringField(FStringView, FString&) const`, `SetStringField(FStringView, FString&&)`, `SetNumberField(FStringView, double)` | `Runtime/Json/Public/Dom/JsonObject.h:451`, `:157`, `:143` (all three already used in the plug-in) |
| `GetID3D12DynamicRHI()`, `ID3D12Device* RHIGetDevice(uint32) const` | `Runtime/D3D12RHI/Public/ID3D12DynamicRHI.h:77`, `:33` (as `SMEncoder.cpp:200`); the header brings `d3d12.h` and `dxgi1_6.h` (`Runtime/Windows/WindowsD3D/Public/Windows/WindowsD3D12ThirdParty.h`) |
| `TRefCountPtr<T>::GetInitReference()` | `Runtime/Core/Public/Templates/RefCounting.h:415` |
| `LUID ID3D12Device::GetAdapterLuid()` | Windows SDK 10.0.26100 `um/d3d12.h:9137` |
| `HRESULT CreateDXGIFactory1(REFIID, void**)` | `shared/dxgi.h:2296`; `dxgi.lib` is linked by `ThirdParty/Windows/DX12/DX12.Build.cs:20`, which our Build.cs already adds |
| `IDXGIFactory4::EnumAdapterByLuid(LUID, REFIID, void**)` | `shared/dxgi1_4.h:935` |
| `IDXGIAdapter3::QueryVideoMemoryInfo(UINT, DXGI_MEMORY_SEGMENT_GROUP, DXGI_QUERY_VIDEO_MEMORY_INFO*)`, `DXGI_MEMORY_SEGMENT_GROUP_LOCAL`, `.CurrentUsage` | `shared/dxgi1_4.h:1341`, `:1299`, `:1303`; the engine makes the same call at `Runtime/D3D12RHI/Private/Windows/WindowsD3D12Device.cpp:1945` |

## Not measured, and what I am not sure of

1. **The C++ has not been compiled.** The signatures were read, not built.
2. **The time.** Nothing is measured. In the start log `LoadMap` of the reef was 1.44 s of the 26 s. To that add (est.): 0.25 s before the travel, the teardown and collection, the links coming back, about 40 control requests at one engine tick each (the quality cvars are sent again although they survive in the process: an easy saving later, left alone so a change is told exactly what a start is), the species' meshes, 0.35 to 0.7 s for each encoder. My guess is 3 to 6 s to the first frame. `last_change_s` will say.
3. **The first visit to a level in a process** still builds its materials at first draw, as after a start; a second visit in the same process should not (est.). If a first visit takes more than 45 s to its first frame it becomes a stop and start, and a quick fault.
4. **The old-world check is fatal** if anything holds the old level. In the plug-in I found nothing that could: no `AddToRoot`; the two `TStrongObjectPtr` are a view's target (transient package, freed with the views) and the sea's parameter collection (an asset); `SMSea` holds the world weakly. Not looked at: anything the levels' own actors or Python-built assets might root.
5. **Teardown in the middle of a run** is the exit path, but at exit a forced end follows 4 s later and hides a slow or stuck one. Here the encoder wait (5 s, then exit 3) and the render flush are really relied on.
6. **`vram_mb`** is DXGI's figure for the whole process on that adapter. That it includes the encoders' surfaces is from the API's description, not checked.
7. **Memory at the peak.** The engine frees before it loads, so the peak should be the larger level, not both (est.). The reef's streaming pool and Nanite and Lumen pools are sized by cvars and stay as they are.
8. **Two faults then off** is my choice; one fault then off would hide a single cold start for ever, never off could cost 45 s at every change.
9. **In the fallbacks the new scene's world child is started twice** (at CHANGING, and again after the stop), as a stop and start always ended the world.
10. **stream_service and the Room page were not run with it.** Their side is unchanged: a scene change is still a new renderer session and a new viewer socket; only the wait gets shorter.
11. **A new control link is assumed to come after the old one has gone** (seconds apart with the plug-in). If the two ever crossed, `control_down` would not run and the views would not be opened again; `self.open.clear()` where `_set_up` recognises the new level would make that certain. Not added: it came up after the last test run.
12. **Docs not touched:** `docs/AQUARIUM.md` section 3 wants the op `map` and the three `stats` fields (`map`, `maps`, `vram_mb`), and `docs/AQUARIUM_NEW_SCENE.md` section 3 the quick way, once it is measured.
