# World feed: drawing the animals, the off-axis camera, the control channel, the plugin build

23 Dec 2026, laptop. Source read: UE 5.9.0 installed build, CL 61469031. Nothing was run in Unreal and nothing was
compiled (MSVC was not on disk when this was written), so every performance figure for Unreal here is a GUESS.
Marks: VERIFIED = read in 5.9 source (file:line) or measured here; REPORTED = docs/web; GUESS.
Paths are relative to `Engine/Source/Runtime` unless they start with `Engine/`.

## 1. Answer

- **Schools: one plain `UInstancedStaticMeshComponent` per species**, Movable, per-instance previous transforms on,
  8 custom floats, body bend in world position offset (WPO). Not HISM.
- **Heroes (sharks, rays, turtles, up to a few dozen): ordinary `USkeletalMeshComponent`**, or
  `UInstancedSkinnedMeshComponent` + `UAnimSequenceTransformProviderDataInstance` when there are many of one kind.
- **Two things silently break TSR and must be done by hand:** give the ISM its previous transforms, and give the
  material the previous frame's swim values. The engine does neither for you.
- **Off-axis: a `UCameraComponent` subclass overriding `GetCameraView`** that sets `FOV`, `AspectRatio`,
  `OffCenterProjectionOffset` and `PerspectiveNearClipPlane`. No view extension or custom local player needed.
- **Two screens: two local players in split screen, one view family.** Lumen allows exactly 2 views.
- **Sockets: Unreal connects out to servers in WSL.** Measured here: no firewall rule, 64 KB in about 0.5 ms.
- **Clock: Unreal buffers snapshots and interpolates**, so a late Python tick never shows.
- **Build: project with a small `Source/` module and explicit Target.cs files, plus `Plugins/SMAquarium`**, built by
  `Build.bat AquariumEditor Win64 Development`.

## 2. Options compared

| | Prev transform | Deformation velocity | CPU per frame | Verdict |
|---|---|---|---|---|
| ISM + WPO | explicit array, public API | yes, if material is given previous inputs | one memcpy-like loop + delta upload | **use for schools** |
| HISM | inherited array, but no batch path | same | one virtual call per instance, plus cluster tree rebuilds | no: built for static foliage |
| ISKM + AnimSequenceTransformProvider | explicit (`SetInstanceTransforms`) | engine keeps current/previous bones | per-instance calls by id; bones on GPU | many heroes of one species |
| ISKM + AnimBank | same | same | same | superseded by the above |
| ISKM + `UAnimRuntimeTransformProviderData` | same | current/previous pose arrays | you fill bone arrays on CPU | procedural spines, later |
| AnimToTexture | ISM's | previous frame passed as custom data, i.e. our own trick | as ISM | only if a baked clip is needed on an ISM |
| Niagara mesh renderer + arrays | previous bindings (`bGenerateAccurateMotionVectors`) | needs same material work | array copy + Niagara system | adds an authored asset and no gain; use for marine snow |

Evidence:
- HISM's batch update is a loop of single `UpdateInstanceTransform` calls: `Engine/Private/HierarchicalInstancedStaticMesh.cpp:2277-2291`
  (VERIFIED); tree rebuilds are triggered through `BuildTreeIfOutdated` (`:2312`, `:194`). There is no HISM override of
  the current+previous batch call.
- ISKM has `SetInstanceTransforms(Id, Current, Previous)` and `SetHasPerInstancePrevTransforms`, but only by id, no
  bulk call (`Engine/Classes/Components/InstancedSkinnedMeshComponent.h`, VERIFIED). It derives from
  `USkinnedMeshComponent`: no animation blueprints (REPORTED, Epic staff,
  https://forums.unrealengine.com/t/animbank-and-instanced-skinned-mesh-component/2734825; the same thread recommends
  ISKM + AnimSequenceTransformProvider over AnimBank from 5.8).
- `UAnimSequenceTransformProviderDataInstance` has `AllocateTrack`, `SetManualPosition(Track, Layer, Position)`,
  `SetPlayRate`, `SetBlendSpacePosition` (`Engine/Classes/Animation/AnimSequenceTransformProviderData.h:1879-1950`,
  VERIFIED). A tail beat can therefore be driven by Python's phase, and a left/right turn by a blend space.
- Known 5.9.0 crash: ISKM + that provider with a mesh physics asset, unless Bounds Quality is Conservative (REPORTED,
  https://forums.unrealengine.com/t/2856855). Strip the physics asset from hero meshes.
- `UAnimRuntimeTransformProviderData` takes bone matrices from C++ each frame, with previous poses
  (`Engine/Classes/Animation/AnimRuntimeTransformProviderData.h`, VERIFIED): the route to spines computed in Python.
- AnimToTexture is marked experimental and computes `PrevFrame` as an extra instance value "needed for motion blur"
  (`Engine/Plugins/Experimental/AnimToTexture/.../AnimToTextureInstancePlaybackHelpers.cpp:106`, VERIFIED). Its
  `Frame - 1` is wrong at any rate other than its sample rate; ours sends the real previous value.
- Prior art: vertex-shader swimming on instanced static meshes is how ABZU drew its schools (REPORTED second hand,
  https://docs.godotengine.org/en/stable/tutorials/performance/vertex_animation/animating_thousands_of_fish.html).
  The original GDC talk was not found, so no fish count is claimed.

## 3. Motion vectors: exactly how they work here

1. **Without per-instance previous transforms an ISM reports zero travel.** The shader falls back to "the instance is
   not dynamic, it cannot move relative to the primitive": `Engine/Shaders/Private/SceneData.ush:1213-1240` (VERIFIED).
   Every fish would smear under TSR. The default `BatchUpdateInstancesTransforms(Start, New, ...)` is this trap.
2. **Turn them on** with `SetHasPerInstancePrevTransforms(true)` (`InstancedStaticMeshComponent.h:320`), then call the
   overload that takes both arrays (`:398`, body `InstancedStaticMesh.cpp:4040-4124`). It `check()`s that the previous
   array exists. The flag reaches the proxy as `bHasPerInstanceDynamicData` (`InstancedStaticMesh.cpp:4953`), which
   needs non-Static mobility (`:4954`) and sets `bAlwaysHasVelocity` (`PrimitiveSceneProxy.cpp:940`). VERIFIED.
3. **The previous transform is used as stored, with no "was this updated this frame" test** (same shader block;
   `LastUpdateSceneFrameNumber` is only read by Nanite culling and debug). So if a frame is rendered without an update,
   the last velocity is repeated. **Write every instance on every rendered frame**, even when nothing moved.
4. **"Previous" means the pose in the last frame Unreal drew**, not Python's previous tick. The plugin keeps it.
5. **WPO is evaluated twice**, once compiled for the previous frame. In that pass `Time` becomes
   `View.PrevFrameGameTime` (`HLSLMaterialTranslator.cpp:5333`) and Instance-to-World becomes the previous matrix
   (`:11450`), **but per-instance custom data has no previous version** (`:14789-14798`). VERIFIED. A swim phase in
   custom data gives a tail with no velocity.
   Fix: send current and previous, and pick with **`UMaterialExpressionPreviousFrameSwitch`** (`MaterialExpressions.cpp:9335`).
   Pins are named "Current Frame" and "Previous Frame" (`:9354`), the names for
   `MaterialEditingLibrary.connect_material_expressions`. That the class is reachable from Python is a GUESS.
6. **Settings.** `r.Velocity.EnableVertexDeformation=1` is right (`PrimitiveSceneProxy.cpp:64`; default 2 is off when
   `r.VelocityOutputPass=2`). Leave `r.VelocityOutputPass` at its default. `r.Velocity.ForceOutput=1` is for testing only.
7. **Spawn or teleport:** previous = current for that frame, transform and swim values both.

## 4. The fish material

- Transform the offset with TransformVector **Instance & Particle Space -> World** (`TRANSFORMSOURCE_Instance`,
  `MaterialExpressionTransform.h:35`). The current `fish.hlsl` uses Local and custom *primitive* data; both must change.
- `aquarium/unreal/Shaders/fish.hlsl` also moves the school along a line. Delete that: Python owns position.
- Set `bUsedWithInstancedStaticMeshes`. In a non-Nanite pixel shader, custom data must come through a vertex
  interpolator (comment at `HLSLMaterialTranslator.cpp:14796`: pixel use "only works with Nanite").
- **Set `MaxWorldPositionOffsetDisplacement`** (cm). It clamps the offset and pads instance bounds
  (`Material.h` comment; `ISMInstanceDataManager.cpp:490`). At 0 the bounds are not extended and tails get culled at
  screen edges and in shadow pages. Use tail amplitude x 1.2.
- Phase wraps at 1 turn, so the shader may only use whole multiples of it (sin(2 pi (phase - s)), sin(4 pi ...)).

Custom floats (8, two float4s; the limit is 255, `Engine/Shaders/Shared/SceneDefinitions.h:19`):

| 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|
| phase | prev phase | amplitude | prev amplitude | yaw bend | prev yaw bend | seed 0..1 | tint/variant |

```hlsl
// s: 0 head .. 1 tail; Phase, Amp, Bend each arrive through a PreviousFrameSwitch; result in instance space, cm
float env  = 0.12 + 0.88 * s * s;
float side = Amp * TAIL_CM * env * sin(6.2831853 * (Phase - s * WAVES)) + Bend * LEN_CM * 0.25 * s * s;
return S * side;
```

## 5. Shadows, GI, cost

- WPO shadows are drawn animated and invalidate virtual shadow pages: `ShadowCacheInvalidationBehavior` Auto
  (`Engine/Public/SceneTypes.h:223-236`). `Rigid` suppresses only the WPO invalidation; transforms still invalidate.
  Try Rigid on tiny distant species. Never `Static`.
- `r.Shadow.Virtual.Clipmap.WPODisableDistance` (default 1) freezes the wave in distant shadow levels, but only where
  the component's `WorldPositionOffsetDisableDistance` is set. Free saving for small fish.
- Schools: `bAffectDynamicIndirectLighting=false`, `bAffectDistanceFieldLighting=false`, `CollisionEnabled=NoCollision`,
  `SetCanEverAffectNavigation(false)`. Each update otherwise does navigation and physics work per instance
  (`InstancedStaticMesh.cpp:4058-4110`).
- Nanite or LODs for the fish: undecided. Both support WPO and velocity; measure both.
- **Do not call `AddInstance`/`RemoveInstance` in flight.** Allocate a fixed pool per species; hide with zero scale.
- **Never pass `bMarkRenderStateDirty=true`**: it recreates the proxy. The change trackers already mark instances
  dirty (`ISMInstanceDataManager.cpp:854-860`) and `SendRenderInstanceData_Concurrent` flushes a delta (`:2211`).
- Custom data in bulk: `SetCustomData(StartIndex, EndIndexInclusive, View)` (`InstancedStaticMeshComponent.h:332`).
- Upload for 2,000 fish is of the order of 250 KB a frame; game thread under 1 ms. GUESS: check with `stat unit` and
  Insights scope `UInstancedStaticMeshComponent::BatchUpdateInstancesTransforms`.

## 6. Off-axis camera

`FMinimalViewInfo::OffCenterProjectionOffset` (`CameraTypes.h:128-130`) is applied after the projection is built, in both
the constrained and unconstrained paths (`CameraStackTypes.cpp:220-240`, `:355-376`): `M[2][0] = -ox`, `M[2][1] = -oy`.
**So it is measured in half-screens**: ox = 1 shifts the window right by half its width. VERIFIED.
`UCineCameraComponent` ships on the same field for sensor shift (`CineCameraComponent.cpp:604-605`), as a precedent.

From the glass corners LL, LR, UL and eye E, in Unreal world cm:

```
Y = norm(LR-LL);  Z = norm(UL-LL);  X = cross(Y, Z)          // X into the scene; view rotation = MakeFromXZ(X, Z)
d = dot(LL-E, X); l = dot(LL-E, Y); r = dot(LR-E, Y); b = dot(LL-E, Z); t = dot(UL-E, Z)
FOV = 2 atan((r-l) / 2d);  AspectRatio = (r-l)/(t-b);  ox = (r+l)/(r-l);  oy = (t+b)/(t-b)
```

Checked numerically here by rebuilding the engine's matrix in numpy: the four glass corners of a rotated, off-centre
screen land on (-1,-1), (1,-1), (-1,1), (1,1).

```cpp
void USMOffAxisCamera::GetCameraView(float Dt, FMinimalViewInfo& V) {
    Super::GetCameraView(Dt, V);
    V.Location = Eye; V.Rotation = FRotationMatrix::MakeFromXZ(X, Z).Rotator();
    V.FOV = Fov; V.AspectRatio = Aspect; V.bConstrainAspectRatio = false;
    V.AspectRatioAxisConstraint = AspectRatio_MaintainXFOV;
    V.OffCenterProjectionOffset = FVector2D(Ox, Oy); V.PerspectiveNearClipPlane = D;
}
```
The camera manager calls it for a camera-actor view target (`PlayerCameraManager.cpp:389`).

**The room is air, not water.** The eye is d cm in front of the glass. Set the near plane to d, so nothing is drawn on
our side of it; `SetVolumetricFogStartDistance(d)`; height fog `SetStartDistance(d)`. The froxel grid starts at
max(near plane, fog start) (`Renderer/Private/VolumetricFog.cpp:1496-1499`), so no slices are wasted. The post-process
absorption must subtract the air path, d / cos(angle). The world service must keep animals behind the glass.

What the renderer does with it:

| System | Behaviour | |
|---|---|---|
| TSR / TAA jitter | added onto the same two matrix cells (`SceneView.h:640-655`); reprojection uses full matrices | fine, VERIFIED for jitter |
| Volumetric fog | full inverse and previous view-projection (`VolumetricFog.cpp:318-323`) | fine, VERIFIED |
| Shadow setup | explicit asymmetric-frustum support (`ShadowSetup.cpp:890-914`, `:3659-3676`) | fine, VERIFIED |
| Culling | frustum planes come from the world-to-clip matrix (`SceneView.cpp:808-819`) | fine, VERIFIED |
| Lumen | no symmetric-FOV use found in `Shaders/Private/Lumen`; not read end to end | likely fine |
| Screen-space denoiser | `TODO(Denoiser): off axis projection` (`Engine/Shaders/Private/ScreenSpaceDenoise/SSDCommon.ush:138`) | avoid features that use SSD |

Alternatives not needed: `ISceneViewExtension::SetupViewProjectionMatrix` (`SceneViewExtension.h:161`, called at the end
of `ULocalPlayer::GetProjectionData`) works but receives no player or view index, so two screens would be ambiguous.
`USceneCaptureComponent2D::CustomProjectionMatrix` "does not currently affect culling" (`SceneCaptureComponent2D.h:103`).

**Two screens.** `UGameInstance::CreateLocalPlayer`, each player's view target its own camera. One
`FSceneViewFamily`, so shadows and Lumen's scene are shared and each view keeps its own TSR history (`LocalPlayer.cpp`
ViewStates). Config: `bUseSplitscreen=True`, `TwoPlayerSplitscreenLayout=Horizontal`: a 3840x4320 surface, two halves.
`LUMEN_MAX_VIEWS` is 2 and Lumen switches off above it (`Engine/Shaders/Shared/LumenDefinitions.h:6`, `Lumen.cpp:231`).
VERIFIED. Two full 4K views on the laptop GPU at 60 is not realistic (GUESS); this is for PC22.

## 7. Clock

- Packets carry world time. Estimate offset as the minimum of (local receive time - world time) over about 2 s.
- Render time = local time - offset - 50 ms, advanced one frame period at a time and slewed gently to target.
- Interpolate between the two snapshots around it: lerp position, nlerp rotation, phase the shortest way forward.
- Late data: extrapolate along the fish's heading at its sent speed for up to 100 ms, then hold, with previous = current.
- Cost is about 50 ms of latency, which nobody can see in a tank. It hides Python garbage collection and WSL hiccups.
- Alternative: strict lockstep through `UEngineCustomTimeStep::UpdateTimeStep` (`EngineCustomTimeStep.h:51`,
  `UEngine::SetCustomTimeStep`, `Engine.h:2569`). Keep it for repeatable offline captures; live, a Python stall
  would freeze the picture.

`UTickableWorldSubsystem::Tick` is the right hook: tickable objects run at `LevelTick.cpp:1824`, before
`UpdateCameraManager` at `:1850` and before end-of-frame render updates. Animals and camera use the same instant. VERIFIED.

## 8. Transport

WSL here is NAT. **WSL listens; Unreal connects out.** Measured on this laptop, Windows Python client to a WSL server,
300 messages at 60 Hz of 64 KB plus a 1-byte ack, TCP_NODELAY:

| Path | p50 | p99 | max |
|---|---|---|---|
| 127.0.0.1 (WSL's localhost relay) | 0.47 ms | 0.91 ms | 1.05 ms |
| WSL's own address | 0.54 ms | 1.40 ms | 2.94 ms |

Both connected with no firewall change or prompt. Use 127.0.0.1: the WSL address changes. If Unreal listened instead,
an inbound rule for the engine exe would be needed. No measurement was made with a video stream sharing the relay.

Two sockets: **state** (binary, WSL to Unreal) and **control** (JSON lines, both ways). Ports by command line
(`-SMState=127.0.0.1:PORT -SMControl=...`), from smconfig, registered in Spectre's `docs/PORTS.md`.

### State format (little-endian; Unreal frame: cm, X forward, Y right, Z up; Python converts once)

Header, 32 bytes, `'<IBBHIIdHHI'`:

| magic u32 `SMAQ` | version u8 | type u8 | flags u16 | payload bytes u32 | seq u32 | world time f64 s | groups u16 | reserved u16 | epoch u32 |
|---|---|---|---|---|---|---|---|---|---|

Type 1 STATE: per group a 16-byte header `'<HHIII'` (species u16, record stride u16 = 32, count u32, first slot u32,
flags u32), then `count` records:

```python
REC = np.dtype([('id','<u4'), ('p','<f4',3), ('q','<i2',4), ('phase','<u2'),   # phase: turns x 65536
                ('amp','u1'), ('yaw','i1'), ('pitch','i1'), ('flags','u1'),    # flags: 1 hidden, 2 teleport
                ('speed','<u2')])                                              # mm/s; itemsize 32, checked
```
Record order is the instance index. 2,000 animals = 64 KB a tick, 31 Mbit/s at 60 Hz.

Type 2 ROSTER, sent on connect and when membership changes, 20 bytes each `'<IHHf4BI'`: id, species, variant, scale,
tint RGBA, seed. It bumps `epoch`; Unreal ignores STATE whose epoch it has not got a roster for. Capacity per species is
fixed in the scene file. Reject any packet whose magic, stride or length is wrong and drop the connection.

### Threads

```
FSMStateReceiver : FRunnable      connect -> RecvAll(header) -> RecvAll(payload) -> validate -> ring
FSMSnapshotRing                   8 preallocated snapshots under a short FCriticalSection
FSMControlLink   : FRunnable      lines in -> TQueue<FString, EQueueMode::Spsc>; replies out by a second queue
```
`TTripleBuffer` (Core) gives latest-only, but interpolation needs history, hence the ring. `FTcpListener`
(`Networking/Public/Common/TcpListener.h`) is only for listening; we connect with
`ISocketSubsystem::Get(PLATFORM_SOCKETSUBSYSTEM)->CreateSocket` + `FSocket::Connect`, `SetNoDelay(true)`, retry each second.
Never touch a UObject off the game thread.

### Control

```
{"id":1,"op":"set","path":"sun.intensity","value":8.0,"ramp_s":2.0}
{"id":2,"op":"set","path":"water.fog_density","value":0.02}
{"id":3,"op":"view","screen":"north","eye":[..],"ll":[..],"lr":[..],"ul":[..]}
{"id":4,"op":"cvar","name":"r.ScreenPercentage","value":"50"}
{"id":5,"op":"scene","map":"/Game/Aquarium/Reef"}
{"id":6,"op":"stats"}            -> {"id":6,"ok":true,"fps":..,"gt_ms":..,"rt_ms":..,"gpu_ms":..,"feed_age_ms":..}
```
Each path maps to a typed setter; an unknown path is an error reply. `ramp_s` is run in the plugin's tick.

| Thing | Call (all VERIFIED present) |
|---|---|
| Material collection | `World->GetParameterCollectionInstance(MPC)->SetScalarParameterValue / SetVectorParameterValue` |
| Sun | `SetIntensity`, `SetLightColor(c, false)`, `SetVolumetricScatteringIntensity`, `SetIndirectLightingIntensity` |
| Fog | `SetFogDensity`, `SetVolumetricFogExtinctionScale`, `SetVolumetricFogAlbedo(FColor)`, `SetVolumetricFogScatteringDistribution`, `SetVolumetricFogDistance`, `SetVolumetricFogStartDistance`, `SetVolumetricFogEmissive` |
| CVars | `GEngine->Exec(World, ...)` |

`SetLightColor`'s second argument is `bSRGB`, default true; our layout is linear. Fog albedo is 8-bit `FColor`.
A collection value has no previous-frame version, so do not drive WPO from one without the PreviousFrameSwitch pair.

## 9. Classes

```
Plugins/SMAquarium (Runtime module, LoadingPhase Default)
  USMAquariumSubsystem : UTickableWorldSubsystem   owns links, clock, params; ticks the rest in order
  USMSchoolComponent   : UInstancedStaticMeshComponent
        Init(Species, Capacity): Movable, SetHasPerInstancePrevTransforms(true), SetNumCustomDataFloats(8), AddInstances
        Apply(Snapshot A, Snapshot B, Alpha): fills Cur; BatchUpdate(0, Cur, Prev); SetCustomData(0, N-1, CD); Prev = Cur
  ASMHero              : AActor + USkeletalMeshComponent
  USMOffAxisCamera     : UCameraComponent
  ASMGameMode          : AGameModeBase              no pawn, no HUD; creates the second player if configured
  FSMParamRegistry     path -> setter, ramps, dump
  (frame encoder: separate note; it needs the world time of the frame being drawn from the subsystem)
```
Order in `Tick`: drain control, advance clock, apply schools, apply heroes, apply views, publish frame time.

## 10. Build

```
Aquarium/
  Aquarium.uproject                      "Modules":[{"Name":"Aquarium","Type":"Runtime","LoadingPhase":"Default"}]
                                         "Plugins": add {"Name":"SMAquarium","Enabled":true}
  Source/Aquarium.Target.cs              Type = TargetType.Game
  Source/AquariumEditor.Target.cs        Type = TargetType.Editor
  Source/Aquarium/Aquarium.Build.cs, Aquarium.cpp   IMPLEMENT_PRIMARY_GAME_MODULE(FDefaultGameModuleImpl, Aquarium, "Aquarium")
  Plugins/SMAquarium/SMAquarium.uplugin
  Plugins/SMAquarium/Source/SMAquarium/SMAquarium.Build.cs, Public/, Private/
```
Both targets: `DefaultBuildSettings = BuildSettingsVersion.V8; IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_9;
ExtraModuleNames.Add("Aquarium");`, as `Templates/TP_Blank`. An older settings version raises a pop-up at start-up
(`Launch/Private/LaunchEngineLoop.cpp:6806-6841`).

```csharp
PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
PublicDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine" });
PrivateDependencyModuleNames.AddRange(new[] { "Sockets", "Networking", "Json", "RenderCore", "RHI" });
```
No editor modules, or the packaged build fails. Without a `Source/` folder UBT would generate temporary targets in
`Intermediate/Source` (`NativeProjects.cs:108-190`); explicit files are steadier.

**Toolchain:** 14.44.0 to 14.44.35210 is **banned**, 14.44.35211 and later is fine (VS 2022 17.14.4+); Windows SDK
10.0.22621 minimum, 26100 preferred (`Engine/Config/Windows/Windows_SDK.json:2-48`). VERIFIED. .NET 10 is bundled.

From WSL, with cwd under `/mnt/c`:

```python
UE = r"C:\Program Files\Epic Games\UE_5.9\Engine\Build\BatchFiles"
PRJ = r"C:\Users\Greg\sm-aquarium\unreal\Aquarium\Aquarium.uproject"
subprocess.run(["cmd.exe", "/d", "/c", UE + r"\Build.bat", "AquariumEditor", "Win64", "Development",
                "-Project=" + PRJ, "-WaitMutex", "-NoHotReload", "-MaxParallelActions=8"], cwd="/mnt/c/Users/Greg")
subprocess.run(["cmd.exe", "/d", "/c", UE + r"\RunUAT.bat", "BuildCookRun", "-project=" + PRJ, "-target=Aquarium",
                "-platform=Win64", "-clientconfig=Development", "-build", "-cook", "-stage", "-pak", "-iostore",
                "-package", "-archive", r"-archivedirectory=C:\Users\Greg\sm-aquarium\package", "-prereqs",
                "-unattended", "-nop4", "-utf8output"], cwd="/mnt/c/Users/Greg")
```
This argument-list form was tested here on `GetDotnetPath.bat` (exit 0). Quoting the path by hand with `/s /c` failed,
and running the .bat directly from WSL gives "Exec format error". The two commands themselves have not been run.

- First editor build 1 to 4 min, later ones 10 to 30 s. First cook 10 to 40 min, mostly shaders. All GUESS.
- Output: `Plugins/SMAquarium/Binaries/Win64/UnrealEditor-SMAquarium.dll` + `UnrealEditor.modules`; receipt
  `Binaries/Win64/AquariumEditor.target`.
- `UnrealEditor.exe Aquarium.uproject /Game/Aquarium/Reef -game ...` loads the project plugin's editor DLL. A stopped
  process is needed to relink it. **Always pass `-unattended`**: without it a missing module or receipt opens a message
  box, invisible off-screen (`LaunchEngineLoop.cpp:6751-6910`). With it that whole check is skipped, so our runner must
  itself confirm the DLL is newer than the sources, and that the plugin connects within N seconds.
- `sync_project()` in `unreal_run.py` already copies the whole `aquarium/unreal` tree, so `Source/` and `Plugins/` go
  with it. It never deletes: a file removed in the repo stays in the workspace and still compiles.

## 11. First checks when it runs

1. One ISM, 500 fish crossing the view: `ShowFlag.VisualizeMotionBlur 1` must show travel and tail motion. Freeze the
   feed: vectors must go to zero.
2. The same with the previous array deliberately not updated, to see the fault once and recognise it.
3. Off-axis: a test grid on the glass plane must fill the frame edge to edge.
4. `stat unit`, `stat gpu` at 500, 2,000 and 5,000 fish, with Nanite and with LODs.
5. Kill and restart the world service: Unreal must hold, reconnect and resume with no smear.
