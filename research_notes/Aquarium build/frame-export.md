# Getting finished frames out of Unreal 5.9: design notes

Question: how the SMAquarium plugin gets each finished 4K60 frame out of a headless Unreal 5.9 (installed build), HEVC-encoded, to stream_service in WSL.

Status marks: **VERIFIED** = read in the 5.9 source or run here; **REPORTED** = docs or web; **GUESS** = my judgement. Nothing was built or run on the GPU, so every GPU time and memory figure here is an estimate.

Paths: `E` = `/mnt/c/Program Files/Epic Games/UE_5.9/Engine`; `RT` = `E/Source/Runtime`; `AVC` = `E/Plugins/Experimental/AVCodecs`.

## 1. Decision

| Point | Choice |
|---|---|
| Hook | Our own `USMAquariumViewportClient : UGameViewportClient`. Its `Draw` renders one view family per screen into our own render target. Not the Slate back buffer, not SceneCapture2D, not PixelStreaming2 |
| Render target | `UTextureRenderTarget2D`, `PF_A2B10G10R10`, 3840x2160, display-encoded (sRGB curve) by the tonemapper |
| Colour | Our own compute shader, RGB to BT.709 limited 4:2:0. Do not let NVENC convert ARGB |
| Encoder input | An `ID3D12Resource` we own: NV12 first, P010 as a config switch |
| Encoder API | Thin class of our own on `nvEncodeAPI.h` (engine module `nvEncode`), D3D12 session, `nvEncodeAPI64.dll` from the driver. Not AVCodecs, not D3D11, not CUDA |
| GPU sync | RHI signals an `ID3D12Fence`; NVENC waits on it on the GPU. No CPU polling |
| HEVC | P1 on the laptop, low-latency tuning, no B-frames, no lookahead, IDR every 60 frames and on connect, high bit rate |
| Transport | One TCP connection per screen. WSL listens, Unreal dials `127.0.0.1`. Small header plus one Annex B access unit |
| Pacing | `UEngineCustomTimeStep` driven by the world service's tick; `t.MaxFPS 0` |
| Back-pressure | The game thread waits for a free encoder slot. The plugin must provide this: offscreen, nothing else does |
| Two screens | Two families over one `FScene` in one process, each with its own persistent view state |

The proposed design stands, with two corrections:
1. **"Capture the frame" becomes "render to our own target".** Offscreen Unreal has no swapchain, and owning the families is also what gives two off-axis views.
2. **Unreal cannot free-run at 60.** It needs a pacing source and explicit GPU back-pressure.

## 2. What -RenderOffscreen really does

- **No Win32 window.** `-RenderOffScreen` creates the null application (`RT/ApplicationCore/Private/Windows/WindowsPlatformApplicationMisc.cpp` ~172-177). The splash is skipped too (`RT/Launch/Private/LaunchEngineLoop.cpp:3126`). VERIFIED. This meets the owner's "no windows on the desktop".
- **No swapchain.** The window's viewport is a plain texture, `SlateOffScreenViewportTexture` (`RT/SlateRHIRenderer/Private/SlateRHIRenderer.cpp:324-332, 343-357`). VERIFIED
- **The back-buffer delegate still fires, but nothing is presented.** It broadcasts at 1299; `EndDrawingViewport` runs only `if IsViewportRHI()` (1321-1331). VERIFIED
- **So there is no vsync and no GPU throttle.** The CPU-to-GPU frame wait lives inside `RHIEndDrawingViewport` (`RT/D3D12RHI/Private/D3D12Viewport.cpp` ~915-931). A comment in `RT/Engine/Private/GameEngine.cpp` ~2055-2068 warns of "unbounded accumulation of resources" without it. `FrameEndSync` syncs only the game, render and RHI threads. VERIFIED
- **`-ResX/-ResY` may be clamped.** `GameEngine.cpp:416-418` on disk has a fix for a clamp to 888x500, but its wording does not look like Epic's. The source may have been edited locally, so the shipped binary may still clamp. Our render targets do not depend on the window size. Pass `-ForceRes` anyway.
- **`t.IdleWhenNotForeground`** idles the game when `!FApp::HasFocus()` (`LaunchEngineLoop.cpp:5479-5491`). Set it to 0. VERIFIED

## 3. Hook options

| Option | Verdict |
|---|---|
| `FSlateRenderer::OnBackBufferReadyToPresent` (PixelStreaming2 `VideoProducerBackBuffer.cpp:26-49`) | Works offscreen. Rejected: one view, tied to window size, an extra Slate composite at 4K, 8/10-bit back-buffer format shared with UI |
| `FCoreDelegates::OnEndFrameRT` + render target (`VideoProducerRenderTarget.cpp:26-49`) | Fine for reading a target; we do not need the delegate because we enqueue straight after our own families |
| `ISceneViewExtension` after tonemap (`RT/Engine/Public/SceneViewExtension.h:123-139, 228-238`) | Usable, but runs inside the graph and still leaves view creation to someone else. Keep for custom water passes |
| `SceneCaptureComponent2D` | Rejected on quality, see below |
| **Own view families in the viewport client** | Chosen |

Why SceneCapture2D is worse (all `RT/Renderer/Private/SceneCaptureRendering.cpp`, VERIFIED):
- "Screen percentage is still not supported in scene capture" (968-979), unless it inherits the main view's. TSR then has no lower resolution to upscale from, so a 4K capture costs native 4K.
- Lumen GI and reflections default to None, and the surface cache to 0.5 (~822-827).
- Lumen in a capture keeps its own scene data in the capture's view state (1491-1504), a second surface cache on an 8 GB card.
- Motion blur is turned off (`SceneCaptureComponent.cpp:187`).

Precedents for the chosen route:
- **nDisplay** drives multi-screen off-axis walls this way: `E/Plugins/Runtime/nDisplay/Source/DisplayCluster/Private/Game/EngineClasses/Basics/DisplayClusterViewportClient.cpp:303-~725`.
- **Movie Render Queue** builds a view with no LocalPlayer: `MoviePipelineImagePassBase.cpp:176-335, 640-700`; its canvas is at `MoviePipelineDeferredPasses.cpp:675`.

## 4. Encoder API

### Linking from a project plugin on an installed engine (VERIFIED)
- Import libraries are shipped for `D3D12RHI`, `Renderer` and `Sockets` under `E/Intermediate/Build/Win64/x64/UnrealEditor/Development/`. NVENC and NVCodecs have theirs under `AVC/NVCodecs/Intermediate/Build/...`.
- `UnrealGame/{Development,Shipping}/*.precompiled` manifests exist for NVCodecs, and Development for D3D12RHI, so a packaged build should link too. Not tested.
- `nvEncode` (`E/Source/ThirdParty/NVIDIA/nvEncode/nvEncode.Build.cs`) only adds an include path. Header version is 12.1 (`nvEncodeAPI.h:114-117`). The driver DLL is present at `C:\Windows\System32\nvEncodeAPI64.dll`.

### Why not Epic's AVCodecs
It links, and its classes are exported (`NVENC_API`). But `AVC/NVCodecs/Source/NVENC/Private/Video/Encoders/VideoEncoderNVENCD3D12.cpp` and its siblings (VERIFIED):
- accept only BGRA8 (106-109), so no NV12 or P010;
- wait on their own input fence, whose value is never incremented (178-181): no real GPU sync with our rendering;
- register, map, unmap and unregister input and output on every frame (122-214);
- allocate a readback output of w x h x 8 bytes (280): about 66 MB at 4K;
- encode, then block in LockBitstream on the calling thread (`VideoEncoderNVENC.cpp:190-203`);
- leave the HEVC VUI commented out (`VideoEncoderConfigNVENC.cpp:356-359`).

It is still a useful worked example. `HardwareEncoders/EncoderNVENC` ships no source in 5.9 (Build.cs and binaries only): ignore it.

### Why not D3D11 or CUDA
Unreal renders in D3D12, so either needs a shared-resource hop. The module's own comment says D3D12 placed textures may not map correctly to a CUDA array (`NVENCModule.cpp:266-268`). NVENC has a native D3D12 interface with fences, which NVIDIA says performs close to the other DirectX interfaces (REPORTED, https://developer.nvidia.com/blog/encoding-for-directx-12-with-video-codec-sdk-11-1/).

### Why not PixelStreaming2
- PixelCapture polls a GPU fence by re-queuing background tasks (`PixelCaptureCapturerRHI.cpp:82-101`).
- PS2 re-pushes old frames on its own timer (`VideoSourceGroup.cpp` ~44-95).
- Its YUV shader uses a BT.601 matrix (`RGBToYUV.usf`).

All VERIFIED.

### Why not let NVENC convert ARGB
FFmpeg found NVENC's internal RGB conversion to be BT.601 limited, and that the VUI does not steer it. REPORTED:
- https://lists.ffmpeg.org/pipermail/ffmpeg-cvslog/2022-August/133327.html
- https://raw.githubusercontent.com/FFmpeg/FFmpeg/master/libavcodec/nvenc.c

### D3D12 rules for NVENC
- Input formats: NV12, YUV420_10BIT, ARGB, ABGR, ABGR10; no 4:4:4 (REPORTED, https://forums.developer.nvidia.com/t/yuv44-hevc-encoding-in-d3d12/197834).
- `NV_ENC_INITIALIZE_PARAMS.bufferFormat` must be set for DX12 (`nvEncodeAPI.h:2091`). VERIFIED
- `inputBuffer` and `outputBitstream` point to `NV_ENC_INPUT_RESOURCE_D3D12` / `NV_ENC_OUTPUT_RESOURCE_D3D12`, each with a fence point (2554-2607). VERIFIED
- `NvEncMapInputResource` gives no synchronisation on D3D12 (3915). Unmap after LockBitstream returns. VERIFIED
- Output is a READBACK buffer, recommended at 2x the raw frame size (REPORTED, https://docs.nvidia.com/video-technologies/video-codec-sdk/13.0/nvenc-video-encoder-api-prog-guide/index.html). At 4K that is about 25 MB for NV12, 50 MB for P010, per slot, in system memory.
- Resource state for the input is not documented in what I could read. Hand it over in COMMON. GUESS

## 5. NV12 inside Unreal: a trap

`PF_NV12` and `PF_P010` exist, and plane UAVs can be made, but `GetPlaneCount(NV12)` returns 1 (`RT/RHICore/Internal/DXGIUtilities.h:259-270`). Unreal's barrier tracking is therefore wrong for the chroma plane. VERIFIED.

So do not wrap the NV12 texture as an RHI texture. Write luma and chroma to two ordinary RDG textures, then copy them natively into planes 0 and 1 of a texture Unreal never sees. The extra copy is about 12.4 MB (NV12) per frame, well under 1 ms (GUESS).

Legacy barriers are the engine default (`r.D3D12.PreferredBarrierImplementation = 1`, `D3D12Adapter.cpp:102-115`), so legacy `ResourceBarrier` calls match. VERIFIED

## 6. Classes

```
SMAquarium/
  SMAquarium.uplugin             LoadingPhase PostConfigInit (global shaders)
  Shaders/Private/SMRgbToYuv.usf
  Source/SMAquarium/
    SMAquariumModule             shader dir mapping, loads NVENC
    SMAquariumViewportClient     Draw(): one family per screen, then Export()
    SMScreenView                 per screen: render target, view state, frustum, exporter
    SMFrameExporter              conversion pass, slot ring, encoder thread
    SMNvencD3D12                 NVENC session wrapper
    SMFrameSender                TCP client thread
    SMTimeStep                   UEngineCustomTimeStep
    SMWorldLink                  receives world state (other brief)
```

Build.cs:
```csharp
PublicDependencyModuleNames.AddRange(new[]{"Core","CoreUObject","Engine"});
PrivateDependencyModuleNames.AddRange(new[]{"RHI","RHICore","RenderCore","Renderer","D3D12RHI",
    "Projects","Sockets","Networking","Slate","SlateCore","nvEncode"});
AddEngineThirdPartyPrivateStaticDependencies(Target, "DX12");
```

DefaultEngine.ini:
```ini
[/Script/Engine.Engine]
GameViewportClientClassName=/Script/SMAquarium.SMAquariumViewportClient
bSmoothFrameRate=False
bUseFixedFrameRate=False
CustomTimeStepClassName=/Script/SMAquarium.SMTimeStep
```
(`Engine.h:808` and `:1703`. VERIFIED that the properties exist.)

### 6.1 Per screen
```cpp
RT = NewObject<UTextureRenderTarget2D>(this);
RT->TargetGamma = 0.f;              // 0 = default 2.2, which the engine treats as sRGB
RT->InitCustomFormat(W, H, PF_A2B10G10R10, /*bForceLinearGamma*/ false);
RT->UpdateResourceImmediate(true);
ViewState.Allocate(World->GetFeatureLevel());   // FSceneViewStateReference, kept for the life of the screen
```
- Do not use `PF_FloatRGBA`: `UTextureRenderTarget2D::GetDisplayGamma` returns 1.0 for it (`TextureRenderTarget2D.cpp:705-723`), so the output would not be display-encoded. VERIFIED
- The tonemapper writes in the target's own format (`PostProcessTonemap.cpp:677-680`), so 10 bits survive. VERIFIED
- Override `AddReferencedObjects` and call `ViewState.GetReference()->AddReferencedObjects(Collector)`, as `LocalPlayer.cpp:1836-1852` does. Without it the garbage collector can take materials the view state holds.

### 6.2 Off-axis frustum
Screen rectangle and eye position in the scene's space; `L,R,T,B` are signed distances from the eye's perpendicular foot to the screen edges, scaled to the near plane:
```cpp
const double k = Near / EyeToScreenDistance;
FMatrix P = MakeAsymmetric(L*k, R*k, T*k, B*k, Near, Near);  // far == near means infinite far
```
Copy the formula from `FDisplayClusterProjectionMath::MakeAsymmetricProjectionMatrix` (`E/Plugins/Runtime/nDisplay/Source/DisplayCluster/Public/Math/DisplayClusterProjectionMath.h:85-114`): a normal left-handed matrix times a Z flip. Copy it rather than depend on nDisplay. The view rotation must be the *screen's* normal, not the direction to the screen centre.

### 6.3 Draw
```cpp
void USMAquariumViewportClient::Draw(FViewport* InViewport, FCanvas* InCanvas)
{
  UWorld* W = GetWorld();
  if (!W || !W->Scene) return;
  TArray<TUniquePtr<FSceneViewFamilyContext>> Fams;  TArray<FSceneViewFamily*> Ptrs;
  TArray<FSMScreenView*> Live;
  for (FSMScreenView& S : Screens)
  {
    if (!S.Exporter->HasClient() || !S.Exporter->HoldsSlot()) continue;   // nobody watching: no GPU work
    FTextureRenderTargetResource* Res = S.RT->GameThread_GetRenderTargetResource();
    auto F = MakeUnique<FSceneViewFamilyContext>(
        FSceneViewFamily::ConstructionValues(Res, W->Scene, FEngineShowFlags(ESFIM_Game))
          .SetTime(W->GetTime()).SetRealtimeUpdate(true));
    F->SceneCaptureSource = SCS_FinalColorLDR;
    F->bIsMainViewFamily = true;
    const bool bFirst = Live.IsEmpty();
    F->bIsFirstViewInMultipleViewFamily = bFirst;
    F->bAdditionalViewFamily = !bFirst;
    F->ViewExtensions = GEngine->ViewExtensions->GatherActiveExtensions(FSceneViewExtensionContext(W->Scene));
    for (auto& X : F->ViewExtensions) X->SetupViewFamily(*F);

    FSceneViewInitOptions O;
    O.ViewFamily = F.Get();
    O.SetViewRectangle(FIntRect(0,0,S.W,S.H));
    O.ViewOrigin = S.EyeLocation;
    O.ViewRotationMatrix = FInverseRotationMatrix(S.ScreenRotation) *
        FMatrix(FPlane(0,0,1,0), FPlane(1,0,0,0), FPlane(0,1,0,0), FPlane(0,0,0,1));
    O.ProjectionMatrix = S.Projection;
    O.SceneViewStateInterface = S.ViewState.GetReference();
    FSceneView* V = new FSceneView(O);
    F->Views.Add(V);
    V->StartFinalPostprocessSettings(S.EyeLocation);
    V->OverridePostProcessSettings(S.PostSettings, 1.f);
    V->EndFinalPostprocessSettings(O);
    V->AntiAliasingMethod = AAM_TSR;
    V->PrimaryScreenPercentageMethod = EPrimaryScreenPercentageMethod::TemporalUpscale;
    for (auto& X : F->ViewExtensions) X->SetupView(*F, *V);
    F->EngineShowFlags.ScreenPercentage = true;
    F->SetScreenPercentageInterface(new FLegacyScreenPercentageDriver(*F, S.ResolutionFraction)); // e.g. 0.5

    IStreamingManager::Get().AddViewInformation(S.EyeLocation, S.W, S.W * S.Projection.M[0][0]);
    W->ViewLocationsRenderedLastFrame.Add(S.EyeLocation);
    Ptrs.Add(F.Get()); Fams.Add(MoveTemp(F)); Live.Add(&S);
  }
  if (Ptrs.IsEmpty()) return;
  W->LastRenderTime = W->GetTimeSeconds();
  FCanvas Canvas(Ptrs[0]->RenderTarget, nullptr, W, W->GetFeatureLevel(), FCanvas::CDM_DeferDrawing, 1.f);
  GetRendererModule().BeginRenderingViewFamilies(&Canvas, Ptrs);
  for (FSMScreenView* S : Live) S->Exporter->Export_GameThread(S->RT, FrameNo, WorldTick);
}
```
- Pattern from the nDisplay and MRQ code above; not compiled.
- `BeginRenderingViewFamilies` (`RT/RenderCore/Public/RendererInterface.h:441-442`) is marked experimental, needs one shared FScene and a non-null canvas, and calls `World->SendAllEndOfFrameUpdates()` itself (`SceneRendering.cpp:5386-5445`). VERIFIED. **Fallback:** loop `BeginRenderingViewFamily`, as nDisplay can (697-709).
- When nothing is rendered, check that the engine's per-frame clean-up still happens; the stock client calls `PerFrameCleanupIfSkipRenderer` in that case (`GameViewportClient.cpp`).

### 6.4 Conversion and hand-over
```cpp
void FSMFrameExporter::Export_GameThread(UTextureRenderTarget2D* RT, uint64 Frame, uint64 Tick)
{
  FTextureRenderTargetResource* Res = RT->GameThread_GetRenderTargetResource();
  FSlot* Slot = TakeHeldSlot();                       // acquired by the time step, section 8
  Slot->Frame = Frame; Slot->Tick = Tick; Slot->FenceValue = ++NextFence;
  ENQUEUE_RENDER_COMMAND(SMExport)([this, Res, Slot](FRHICommandListImmediate& RHICmdList)
  {
    FRDGBuilder G(RHICmdList);
    FRDGTextureRef Src = RegisterExternalTexture(G, Res->GetRenderTargetTexture(), TEXT("SM.Src"));
    FRDGTextureRef Y  = G.CreateTexture(FRDGTextureDesc::Create2D({W,H},     PF_R8,   FClearValueBinding::None, TexCreate_UAV), TEXT("SM.Y"));
    FRDGTextureRef UV = G.CreateTexture(FRDGTextureDesc::Create2D({W/2,H/2}, PF_R8G8, FClearValueBinding::None, TexCreate_UAV), TEXT("SM.UV"));
    // 10-bit: PF_G16 and PF_G16R16
    AddRgbToYuvPass(G, Src, Y, UV, Frame);            // FComputeShaderUtils::AddPass, groups of 8x8 chroma texels
    FCopyParams* P = G.AllocParameters<FCopyParams>(); // RDG_TEXTURE_ACCESS(Y/UV, ERHIAccess::CopySrc)
    P->Y = Y; P->UV = UV;
    G.AddPass(RDG_EVENT_NAME("SM.Nv12Copy"), P, ERDGPassFlags::Copy | ERDGPassFlags::NeverCull,
      [this, Slot, Y, UV](FRHICommandList& Cmd)
      {
        FRHITexture* Yt = Y->GetRHI(); FRHITexture* UVt = UV->GetRHI();
        Cmd.EnqueueLambda([this, Slot, Yt, UVt](FRHICommandList& Ex)
        {
          ID3D12DynamicRHI* D = GetID3D12DynamicRHI();
          D->RHIFlushResourceBarriers(Ex, 0);
          ID3D12GraphicsCommandList* CL = D->RHIGetGraphicsCommandList(Ex, 0);
          Barrier(CL, Slot->Nv12, COMMON, COPY_DEST);
          for (UINT Plane = 0; Plane < 2; ++Plane) {
            CD3DX12_TEXTURE_COPY_LOCATION Dst(Slot->Nv12, Plane);
            CD3DX12_TEXTURE_COPY_LOCATION S(D->RHIGetResource(Plane ? UVt : Yt), 0);
            CL->CopyTextureRegion(&Dst, 0, 0, 0, &S, nullptr);
          }
          Barrier(CL, Slot->Nv12, COPY_DEST, COMMON);
          D->RHIFinishExternalComputeWork(Ex, 0, CL);
          D->RHISignalManualFence(Ex, InputFence, Slot->FenceValue);   // closes the list, signals after it
          SubmitQueue.Enqueue(Slot); SubmitEvent->Trigger();
        });
      });
    G.Execute();
    RHICmdList.ImmediateFlush(EImmediateFlushType::DispatchToRHIThread);
  });
}
```
- The D3D12 functions are in `RT/D3D12RHI/Public/ID3D12DynamicRHI.h:28-65`. The fence and command-list calls act on the *executing* context, so they belong in the RHI lambda (`D3D12RHI.cpp:665-669, 738-, 762-770`). VERIFIED
- `RHISignalManualFence` asserts a single GPU. Do not pass `-MaxGPUCount` above 1.
- The shader treats the source as already display-encoded R'G'B'. It must not be read through an sRGB view.

Shader, matching `rgba_to_nv12` in `stream_service/gpu.py` so colours agree with every other scene:
```hlsl
float3 K = float3(0.2126, 0.7152, 0.0722);
// per 2x2 block; c = mean of the four R'G'B'
Y  = ( 16 + 219 * dot(rgb, K)) / 255 + dither;
Cb = (128 + 224 * dot(c, float3(-0.114572, -0.385428,  0.5     ))) / 255;
Cr = (128 + 224 * dot(c, float3( 0.5     , -0.454153, -0.045847))) / 255;
// 10-bit: code = 64 + 876*Y' and 512 + 896*C; stored value = code * 64 / 65535
```
stream_service averages 2x2 chroma (centre siting), so do the same here.

### 6.5 The slot ring
Three slots per screen (four if the encoder jitters):
```cpp
struct FSlot { ID3D12Resource* Nv12; ID3D12Resource* Bits; NV_ENC_REGISTERED_PTR InReg, OutReg;
               uint64 FenceValue, Frame, Tick; };
```
- `Nv12`: `CreateCommittedResource`, DEFAULT heap, `DXGI_FORMAT_NV12` or `P010`, state COMMON.
- `Bits`: buffer on a READBACK heap, state COPY_DEST.
- Register once at start (`NV_ENC_INPUT_IMAGE` with the frame format; `NV_ENC_OUTPUT_BITSTREAM` with `NV_ENC_BUFFER_FORMAT_U8`, width = bytes, height = 1). Map and unmap per frame.

### 6.6 Encoder thread (one per screen)
```cpp
FSlot* S = WaitForSubmitted();
NV_ENC_MAP_INPUT_RESOURCE MI{NV_ENC_MAP_INPUT_RESOURCE_VER}, MO{NV_ENC_MAP_INPUT_RESOURCE_VER};
MI.registeredResource = S->InReg;  nv.nvEncMapInputResource(Enc, &MI);
MO.registeredResource = S->OutReg; nv.nvEncMapInputResource(Enc, &MO);
NV_ENC_INPUT_RESOURCE_D3D12 In{NV_ENC_INPUT_RESOURCE_D3D12_VER};
In.pInputBuffer = MI.mappedResource;
In.inputFencePoint = {NV_ENC_FENCE_POINT_D3D12_VER}; In.inputFencePoint.pFence = InputFence;
In.inputFencePoint.waitValue = S->FenceValue; In.inputFencePoint.bWait = 1;
NV_ENC_OUTPUT_RESOURCE_D3D12 Out{NV_ENC_OUTPUT_RESOURCE_D3D12_VER};
Out.pOutputBuffer = MO.mappedResource;
Out.outputFencePoint = {NV_ENC_FENCE_POINT_D3D12_VER}; Out.outputFencePoint.pFence = OutputFence;
Out.outputFencePoint.signalValue = ++OutVal; Out.outputFencePoint.bSignal = 1;
NV_ENC_PIC_PARAMS P{NV_ENC_PIC_PARAMS_VER};
P.pictureStruct = NV_ENC_PIC_STRUCT_FRAME; P.inputBuffer = &In; P.outputBitstream = &Out;
P.bufferFmt = MI.mappedBufferFmt; P.inputWidth = W; P.inputHeight = H; P.inputTimeStamp = S->Frame;
if (bWantIdr.exchange(false)) P.encodePicFlags = NV_ENC_PIC_FLAG_FORCEIDR | NV_ENC_PIC_FLAG_OUTPUT_SPSPPS;
nv.nvEncEncodePicture(Enc, &P);
NV_ENC_LOCK_BITSTREAM L{NV_ENC_LOCK_BITSTREAM_VER}; L.outputBitstream = &Out;
nv.nvEncLockBitstream(Enc, &L);                       // blocks this thread only
Sender->Push(S->Frame, S->Tick, L.pictureType == NV_ENC_PIC_TYPE_IDR, L.bitstreamBufferPtr, L.bitstreamSizeInBytes);
nv.nvEncUnlockBitstream(Enc, L.outputBitstream);
nv.nvEncUnmapInputResource(Enc, MI.mappedResource); nv.nvEncUnmapInputResource(Enc, MO.mappedResource);
ReleaseSlot(S);
```
One thread that submits and then blocks is enough while an encode takes less than a frame. NVIDIA's guide says to keep the blocking lock off the thread that uses DXGI; we have no DXGI present, so that hazard does not arise.

Session: `NvEncodeAPICreateInstance`, then `nvEncOpenEncodeSessionEx` with `deviceType = NV_ENC_DEVICE_TYPE_DIRECTX`, `device = GetID3D12DynamicRHI()->RHIGetDevice(0)`, `apiVersion = NVENCAPI_VERSION`.

## 7. HEVC settings

```cpp
nv.nvEncGetEncodePresetConfigEx(Enc, NV_ENC_CODEC_HEVC_GUID, NV_ENC_PRESET_P1_GUID,
                                NV_ENC_TUNING_INFO_LOW_LATENCY, &Preset);   // then override:
Init.enableEncodeAsync = 0; Init.enablePTD = 1; Init.frameRateNum = 60; Init.frameRateDen = 1;
Init.bufferFormat = NV_ENC_BUFFER_FORMAT_NV12;          // or YUV420_10BIT; required on DX12
Init.splitEncodeMode = NV_ENC_SPLIT_DISABLE_MODE;       // auto on cards with 2+ encoders
Cfg.profileGUID = NV_ENC_HEVC_PROFILE_MAIN_GUID;        // MAIN10 for P010
Cfg.gopLength = 60; Cfg.frameIntervalP = 1;
Cfg.rcParams.rateControlMode = NV_ENC_PARAMS_RC_VBR;
Cfg.rcParams.averageBitRate = 100'000'000; Cfg.rcParams.maxBitRate = 150'000'000;
Cfg.rcParams.enableAQ = 1; Cfg.rcParams.enableLookahead = 0; Cfg.rcParams.multiPass = NV_ENC_MULTI_PASS_DISABLED;
auto& H = Cfg.encodeCodecConfig.hevcConfig;
H.idrPeriod = 60; H.repeatSPSPPS = 1; H.outputAUD = 1; H.chromaFormatIDC = 1;
H.pixelBitDepthMinus8 = 0;                              // 2 for Main10
H.level = NV_ENC_LEVEL_AUTOSELECT; H.tier = NV_ENC_TIER_HEVC_HIGH;
auto& V = H.hevcVUIParameters;
V.videoSignalTypePresentFlag = 1; V.videoFullRangeFlag = 0; V.colourDescriptionPresentFlag = 1;
V.colourPrimaries = V.transferCharacteristics = V.colourMatrix = 1 /* BT.709 */;
```
The bit rate is a GUESS: this leg is local and gets re-encoded, so spend bits to avoid stacking two lossy passes. Weighted prediction is not supported on DX12 (REPORTED, NVENC guide).

**The preset is set by encoder load, because stream_service shares the engine.** From NVIDIA's 1080p table (REPORTED, https://docs.nvidia.com/video-technologies/video-codec-sdk/13.0/nvenc-application-note/index.html), Blackwell, low latency, divided by 4 for 4K:

| Preset | 4K rate | Time per frame | Share of one engine at 60 fps |
|---|---|---|---|
| P1 | ~280 fps | 3.5 ms | ~21% |
| P3 | ~132 fps | 7.6 ms | ~45% |
| P5 | ~126 fps | 7.9 ms | ~47% |

- stream_service already encodes 4K60 at P4 per TV (`stream_service/encode/nvenc.py`), so about 46%.
- One screen: P1 here gives about 67% of an engine. P3 here gives about 91%, too close.
- **Two 4K60 screens on a one-encoder card: about 134%. It does not fit** unless stream_service's encodes also drop to P1, or this leg is sent at a lower resolution.
- These are peak-clock figures. A 60 W laptop may be slower.

**8 or 10 bit.** Begin with NV12: `clip_player`'s kernel already reads it. Then test P010 on the dark blue gradients, where 8-bit banding is likely. stream_service's frame is 8-bit RGBA, so it must dither when it converts down; it already debands and dithers in its final NV12 step.

## 8. Pacing

What the engine offers (VERIFIED, `RT/Engine/Private/UnrealEngine.cpp:2980-~3230`):
- `t.MaxFPS 60` sleeps then spins, measured from the previous frame. Overshoot accumulates, so it drifts against any other 60 Hz clock.
- `bUseFixedFrameRate` gives a fixed delta, and falls behind real time when late.
- `-benchmark` / `-UseFixedTimeStep` never waits.

`UEngineCustomTimeStep` replaces all of them (`EngineCustomTimeStep.h:36-57`):
```cpp
bool USMTimeStep::UpdateTimeStep(UEngine*)
{
  const bool bTick = WorldLink->WaitForNewerTick(LastTick, /*ms*/ 100);  // paced by the world service
  AcquireSlots(/*ms*/ 100);        // every live exporter takes one free slot: this is the GPU back-pressure
  UpdateApplicationLastTime();
  FApp::SetCurrentTime(FPlatformTime::Seconds());
  FApp::SetDeltaTime(bTick ? (Tick - LastTick) / 60.0 : 1.0 / 60.0);
  return false;                    // we have done the timing
}
```
- **One clock.** stream_service's frame clock should drive the world service, and the world service should drive Unreal. Two free 60 Hz clocks beat against each other and show as a repeated or dropped frame every so often.
- If a slot does not free in 100 ms, skip that frame and log it. Never block for ever: a hung encoder must not hang the process.
- Animate from the world tick, never from measured frame time.
- Expected delay from world tick to decoded frame: 2 to 3 frames, 35 to 50 ms (GUESS). Fine for an aquarium.

## 9. Transport

- WSL here uses NAT networking: WSL `172.24.247.243`, gateway `172.24.240.1`. VERIFIED. PC22 not checked.
- **WSL listens and Unreal dials `127.0.0.1:<port>`** through WSL's localhost forwarding. That needs no inbound Windows firewall rule. Not measured, but the load is about 12-19 MB/s. If it proves flaky, dial WSL's own address.
- One connection per screen, so a stall on one cannot hold up the other.
- Suggested ports: 8707 world state, 8708 frames. `docs/PORTS.md` lists 8707 up as unallocated; register them there.
- `ISocketSubsystem::Get(PLATFORM_SOCKETSUBSYSTEM)->CreateSocket(NAME_Stream, TEXT("SMFrames"))`, `SetNoDelay(true)`, `SetSendBufferSize(8 MB)`. The sender has its own thread and reconnects every second.
- Queue limit 4 access units. When full, drop everything up to the next IDR and set `bWantIdr`. Never drop a single P-frame: everything after it would be corrupt.
- On connect: set `bWantIdr` and send nothing until that IDR.

Proposed header, little-endian, 64 bytes (the lead fixes the contract):

| Offset | Type | Field |
|---|---|---|
| 0 | char[4] | `SMAQ` |
| 4 | u16 | version = 1 |
| 6 | u16 | header bytes = 64 |
| 8 | u32 | payload bytes |
| 12 | u16 | screen index |
| 14 | u16 | flags: 1 = IDR, 2 = discontinuity |
| 16 | u16, u16 | width, height |
| 20 | u8, u8, u16 | codec (1 = HEVC), bit depth, fps |
| 24 | u64 | frame number |
| 32 | u64 | world tick drawn |
| 40 | u64 | world time, microseconds |
| 48 | u64 | encode-done time, sender's clock, microseconds |
| 56 | u64 | reserved, 0 |

The payload is one Annex B access unit: AUD, then VPS/SPS/PPS on an IDR, then slices.

## 10. Receiving side (stream_service)

`clip_player.py` opens files with `SimpleDecoder`. A live stream wants the lower-level decoder. Checked in the installed PyNvVideoCodec 2.2.3 with the GPU hidden: `PacketData()` can be built by hand and its `bsl`, `bsl_data`, `pts` and `decode_flag` are writable; `VideoPacketFlag.ENDOFPICTURE` and `DisplayDecodeLatencyType.ZERO` exist. VERIFIED. No demuxer or FFmpeg is needed:
```python
dec = nvc.CreateDecoder(gpuid=gpu, codec=nvc.cudaVideoCodec.HEVC, cudacontext=ctx, cudastream=int(stream.ptr),
                        usedevicememory=True, latency=nvc.DisplayDecodeLatencyType.ZERO)
pkt = nvc.PacketData()
pkt.bsl_data = address_of(buf); pkt.bsl = n; pkt.pts = frame_no   # keep buf alive through Decode
pkt.decode_flag = int(nvc.VideoPacketFlag.ENDOFPICTURE.value)     # emit this picture now
for f in dec.Decode(pkt): ...                                     # NV12 or P016 planes as CUDA arrays
```
Actual decoding this way is untested. Keep the rest of `clip_player`'s design: its own thread, slot buffers, the render thread never waits. Hold the newest two frames and show the last one if a frame is late.

## 11. Two screens

- Two families in one `BeginRenderingViewFamilies` call, one `FSceneViewStateReference` each: separate TSR and Lumen history, one world, one tick, so an animal crossing between screens is always in step.
- Separate families rather than one double-width split-screen family: the targets may differ in size, and transient memory can be reused from one to the next (GUESS on how much).
- Shared: simulation, scene update, instance data, much of the Lumen scene. Doubled: base pass, shadows for each frustum, TSR, translucency, conversion and encode. Expect roughly 1.7-2x one view (GUESS). Two 4K60 views are for PC22, not the 60 W laptop.
- If the two TVs hang on different GPUs in PC22, this still works: the second stream is decoded on the other card. It must not be split between two Unreal processes.

## 12. Command line

```
UnrealEditor.exe <Aquarium.uproject> /Game/Maps/<Scene> -game -RenderOffscreen -ForceRes -ResX=640 -ResY=360
  -unattended -nosplash -nosound -NoVerifyGC -log
  -ExecCmds="r.VSync 0,t.MaxFPS 0,t.IdleWhenNotForeground 0,r.MotionBlurQuality 0"
```
Put the settled cvars in `DefaultEngine.ini` under `[SystemSettings]`; the command line is for trying values. Motion blur off is only a starting value.

## 13. Order of work

1. Plugin compiles against the installed engine; `Draw` renders one family to a target; a PNG of that target looks the same as a normal `-game` view.
2. Encoder and sender, writing to a `.h265` file first. `ffprobe` must report bt709, tv range, 60 fps. Encode grey, red, green and blue patches and compare the codes with `gpu.py`.
3. TCP into the aquarium Source.
4. Custom time step locked to the world tick; run an hour and count repeats and drops.
5. Second screen; P010; preset and bit rate.

For a quick picture before step 2, Epic's `FVideoEncoderNVENCD3D12` with a BGRA8 target would work, with BT.601 colours and no proper GPU sync. I would skip it: our own wrapper is about 300 lines.

## 14. Risks

1. **Performance is unmeasured.** Lumen, TSR to 4K, two encodes and one decode on a 60 W, 8 GB laptop card may not hold 60. Knobs: resolution fraction, 1440p export, Lumen quality.
2. **Encoder load with two screens** on a one-encoder card (section 7).
3. **`BeginRenderingViewFamilies` is experimental**; the per-family loop is the fallback.
4. **NVENC's D3D12 input state** is assumed to be COMMON. Turn on the D3D12 debug layer (`-d3ddebug`) for the first run.
5. **A fence that never signals** (device lost, aborted frame) blocks LockBitstream for ever. Use a watchdog that restarts the process.
6. **Memory on 8 GB** alongside stream_service. Measure early.
7. **Installed-engine packaging** with a D3D12RHI dependency is expected to work from the manifests, not tested.
8. **PC22's WSL networking and per-TV GPU layout** were not checked.
