#include "SMEncoder.h"

#include "Async/Async.h"
#include "Dom/JsonObject.h"
#include "HAL/PlatformProcess.h"
#include "ID3D12DynamicRHI.h"
#include "Misc/OutputDeviceRedirector.h"
#include "RenderGraphBuilder.h"
#include "RenderGraphUtils.h"
#include "RenderingThread.h"
#include "SMConvert.h"
#include "SMProtocol.h"
#include "TextureResource.h"

#include "Windows/AllowWindowsPlatformTypes.h"
#include "nvEncodeAPI.h"
#include "Windows/HideWindowsPlatformTypes.h"

static TAutoConsoleVariable<int32> CVarHdrAq(TEXT("sm.HdrAq"), 12,
	TEXT("How far NVENC moves bits to the flat parts of an HDR view, 1 to 15; 0: not at all. It runs on the card's own compute units. Read as a view opens."));

static constexpr int32 NumPlaces = 3;
static constexpr double HangSeconds = 10.0;

void SMDie(const TCHAR* Why)
{
	UE_LOG(LogSMAquarium, Error, TEXT("%s: ending the process"), Why);
	GLog->FlushThreadedLogs();
	GLog->Flush();
	FPlatformMisc::RequestExitWithStatus(true, 3);
}

// ---------------------------------------------------------------- the line

FSMVideoLink::FSMVideoLink(const FIPv4Endpoint& Service, const FSMVideoFormat& InFormat)
	: FSMLinkThread(TEXT("SMVideo"), Service)
	, Format(InFormat)
{
	Start();
}

void FSMVideoLink::Hello(FJsonObject& Line)
{
	Line.SetStringField(TEXT("role"), TEXT("video"));
	Line.SetNumberField(TEXT("view"), Format.View);
	Line.SetStringField(TEXT("screen"), Format.Screen);
	Line.SetStringField(TEXT("codec"), TEXT("hevc"));
	Line.SetNumberField(TEXT("w"), Format.SentWidth);
	Line.SetNumberField(TEXT("h"), Format.SentHeight);
	Line.SetNumberField(TEXT("fps"), Format.Fps);
	Line.SetStringField(TEXT("pixfmt"), Format.bHdr ? TEXT("p010") : TEXT("nv12"));
	Line.SetStringField(TEXT("matrix"), Format.bHdr ? TEXT("bt2020-pq") : TEXT("bt709"));
	Line.SetStringField(TEXT("range"), TEXT("limited"));
	Line.SetNumberField(TEXT("epoch"), Format.Epoch);
}

void FSMVideoLink::Push(TArray<uint8>&& Message, bool bKey)
{
	FScopeLock Hold(&Lock);
	if (Queue.Num() >= MaxQueue)
	{
		UE_LOG(LogSMAquarium, Warning, TEXT("view %d: the line is behind; on to the next key frame"), Format.View);
		Queue.Reset();
		bWaitKey = bGap = true;
		RequestKey();
	}
	if (!IsConnected() || (bWaitKey && !bKey))
	{
		return;
	}
	if (bGap)
	{
		reinterpret_cast<SM::FHeader*>(Message.GetData())->Flags |= SM::Discontinuity;
	}
	bWaitKey = bGap = false;
	Queue.Add(MoveTemp(Message));
	Wake->Trigger();
}

void FSMVideoLink::Serve()
{
	{
		FScopeLock Hold(&Lock);
		Queue.Reset();
		bWaitKey = bGap = true;
	}
	RequestKey();
	while (!bStop)
	{
		TArray<uint8> Message;
		{
			FScopeLock Hold(&Lock);
			if (Queue.Num())
			{
				Message = MoveTemp(Queue[0]);
				Queue.RemoveAt(0);
			}
		}
		if (Message.Num())
		{
			if (!SendAll(Message.GetData(), Message.Num()))
			{
				return;
			}
		}
		else if (!Wake->Wait(500))
		{
			uint8 Nothing[16];
			int32 Got = 0;
			if (!ReceiveSome(Nothing, sizeof(Nothing), Got, 0))		// the service sends nothing here: this only sees it hang up
			{
				return;
			}
		}
	}
}

// ---------------------------------------------------------------- NVENC on Direct3D 12

struct FSMEncoderCore
{
	struct FPlace
	{
		TRefCountPtr<ID3D12Resource> Nv12;
		TRefCountPtr<ID3D12Resource> Bits;
		NV_ENC_REGISTERED_PTR Input = nullptr;
		NV_ENC_REGISTERED_PTR Output = nullptr;
		uint64 Fence = 0;
		uint32 Seq = 0;
		double Time = 0.0;
		float Gain = 1.f;
		int32 Panel = -1;		// the serial of the panel written over it
	};

	FPlace Places[NumPlaces];
	TQueue<int32, EQueueMode::Mpsc> Free;
	TQueue<int32, EQueueMode::Mpsc> Drawn;		// recorded by the RHI, in order
	std::atomic<int32> Taken{0};
	FEvent* FreeEvent = FPlatformProcess::GetSynchEventFromPool(false);

	TRefCountPtr<ID3D12Fence> InputFence;		// signalled by Unreal's queue when the NV12 is written
	TRefCountPtr<ID3D12Fence> OutputFence;
	uint64 NextInput = 0;
	uint64 NextOutput = 0;
	HANDLE FenceReached = CreateEventW(nullptr, false, false, nullptr);

	NV_ENCODE_API_FUNCTION_LIST Nv = {NV_ENCODE_API_FUNCTION_LIST_VER};
	void* Session = nullptr;
	NV_ENC_BUFFER_FORMAT InputFormat = NV_ENC_BUFFER_FORMAT_NV12;
	FString Error;

	~FSMEncoderCore()
	{
		if (Session)
		{
			for (FPlace& Place : Places)
			{
				if (Place.Input) Nv.nvEncUnregisterResource(Session, Place.Input);
				if (Place.Output) Nv.nvEncUnregisterResource(Session, Place.Output);
			}
			Nv.nvEncDestroyEncoder(Session);
		}
		CloseHandle(FenceReached);
		FPlatformProcess::ReturnSynchEventToPool(FreeEvent);
	}

	void GiveBack(int32 Index)
	{
		Free.Enqueue(Index);
		--Taken;
		FreeEvent->Trigger();
	}

	bool Fail(const TCHAR* What, const FString& Detail)
	{
		Error = FString::Printf(TEXT("%s: %s"), What, *Detail);
		return false;
	}
	bool Ok(NVENCSTATUS Status, const TCHAR* What)
	{
		if (Status == NV_ENC_SUCCESS)
		{
			return true;
		}
		const char* Said = Session && Nv.nvEncGetLastErrorString ? Nv.nvEncGetLastErrorString(Session) : "";
		return Fail(What, FString::Printf(TEXT("NVENC status %d %hs"), int32(Status), Said ? Said : ""));
	}
	bool Ok(HRESULT Result, const TCHAR* What)
	{
		return SUCCEEDED(Result) || Fail(What, FString::Printf(TEXT("0x%08x"), uint32(Result)));
	}

	bool Open(const FSMVideoFormat& Format);
	bool Encode(FPlace& Place, bool bKey, const FSMVideoFormat& Format, FSMVideoLink& Link);
};

bool FSMEncoderCore::Open(const FSMVideoFormat& Format)
{
	void* Dll = FPlatformProcess::GetDllHandle(TEXT("nvEncodeAPI64.dll"));
	using FCreate = NVENCSTATUS(NVENCAPI*)(NV_ENCODE_API_FUNCTION_LIST*);
	const FCreate Create = Dll ? reinterpret_cast<FCreate>(FPlatformProcess::GetDllExport(Dll, TEXT("NvEncodeAPICreateInstance"))) : nullptr;
	if (!Create)
	{
		return Fail(TEXT("nvEncodeAPI64.dll"), TEXT("not found: is this an NVIDIA GPU?"));
	}
	ID3D12Device* Device = GetID3D12DynamicRHI()->RHIGetDevice(0);
	NV_ENC_OPEN_ENCODE_SESSION_EX_PARAMS OpenParams = {NV_ENC_OPEN_ENCODE_SESSION_EX_PARAMS_VER};
	OpenParams.deviceType = NV_ENC_DEVICE_TYPE_DIRECTX;
	OpenParams.device = Device;
	OpenParams.apiVersion = NVENCAPI_VERSION;
	if (!Ok(Create(&Nv), TEXT("NvEncodeAPICreateInstance")) || !Ok(Nv.nvEncOpenEncodeSessionEx(&OpenParams, &Session), TEXT("open session")))
	{
		return false;
	}

	// an HDR view can go to the screen as it is (stream_service/direct.py), at the rate the house's network has room for: it gets what stream_service's own encoder uses
	const GUID Speeds[] = {NV_ENC_PRESET_P1_GUID, NV_ENC_PRESET_P2_GUID, NV_ENC_PRESET_P3_GUID, NV_ENC_PRESET_P4_GUID, NV_ENC_PRESET_P5_GUID,
		NV_ENC_PRESET_P6_GUID, NV_ENC_PRESET_P7_GUID};
	const GUID Speed = Speeds[Format.bHdr ? FMath::Clamp(Format.Preset, 1, 7) - 1 : 0];
	NV_ENC_PRESET_CONFIG Preset = {NV_ENC_PRESET_CONFIG_VER};
	Preset.presetCfg.version = NV_ENC_CONFIG_VER;
	if (!Ok(Nv.nvEncGetEncodePresetConfigEx(Session, NV_ENC_CODEC_HEVC_GUID, Speed, NV_ENC_TUNING_INFO_LOW_LATENCY, &Preset), TEXT("preset")))
	{
		return false;
	}
	NV_ENC_CONFIG& Config = Preset.presetCfg;
	Config.profileGUID = Format.bHdr ? NV_ENC_HEVC_PROFILE_MAIN10_GUID : NV_ENC_HEVC_PROFILE_MAIN_GUID;
	Config.gopLength = NVENC_INFINITE_GOPLENGTH;
	Config.frameIntervalP = 1;
	NV_ENC_RC_PARAMS& Rate = Config.rcParams;
	Rate.rateControlMode = NV_ENC_PARAMS_RC_VBR;
	Rate.averageBitRate = uint32(Format.Bitrate);
	Rate.maxBitRate = uint32(Format.Bitrate + Format.Bitrate / 4);
	Rate.vbvBufferSize = Rate.vbvInitialDelay = Rate.maxBitRate / 10;
	Rate.enableAQ = Rate.enableTemporalAQ = Rate.enableLookahead = 0;
	if (Format.bHdr)
	{
		const int32 Strength = FMath::Clamp(CVarHdrAq.GetValueOnAnyThread(), 0, 15);
		Rate.enableAQ = Strength > 0;
		Rate.aqStrength = Strength;
	}
	Rate.multiPass = NV_ENC_MULTI_PASS_DISABLED;
	NV_ENC_CONFIG_HEVC& Hevc = Config.encodeCodecConfig.hevcConfig;
	Hevc.idrPeriod = NVENC_INFINITE_GOPLENGTH;
	Hevc.repeatSPSPPS = 1;
	Hevc.outputAUD = 1;
	Hevc.chromaFormatIDC = 1;
	Hevc.pixelBitDepthMinus8 = Format.bHdr ? 2 : 0;
	Hevc.level = NV_ENC_LEVEL_AUTOSELECT;
	Hevc.tier = NV_ENC_TIER_HEVC_HIGH;
	NV_ENC_CONFIG_HEVC_VUI_PARAMETERS& Vui = Hevc.hevcVUIParameters;
	Vui.videoSignalTypePresentFlag = 1;
	Vui.videoFormat = NV_ENC_VUI_VIDEO_FORMAT_UNSPECIFIED;
	Vui.videoFullRangeFlag = 0;
	Vui.colourDescriptionPresentFlag = 1;
	Vui.colourPrimaries = Format.bHdr ? NV_ENC_VUI_COLOR_PRIMARIES_BT2020 : NV_ENC_VUI_COLOR_PRIMARIES_BT709;
	Vui.transferCharacteristics = Format.bHdr ? NV_ENC_VUI_TRANSFER_CHARACTERISTIC_SMPTE2084 : NV_ENC_VUI_TRANSFER_CHARACTERISTIC_BT709;
	Vui.colourMatrix = Format.bHdr ? NV_ENC_VUI_MATRIX_COEFFS_BT2020_NCL : NV_ENC_VUI_MATRIX_COEFFS_BT709;
	Vui.chromaSampleLocationFlag = 1;		// type 0: left
	Vui.chromaSampleLocationTop = Vui.chromaSampleLocationBot = 0;

	NV_ENC_INITIALIZE_PARAMS Init = {NV_ENC_INITIALIZE_PARAMS_VER};
	Init.encodeGUID = NV_ENC_CODEC_HEVC_GUID;
	Init.presetGUID = Speed;
	Init.tuningInfo = NV_ENC_TUNING_INFO_LOW_LATENCY;
	Init.encodeWidth = Init.darWidth = Init.maxEncodeWidth = Format.SentWidth;
	Init.encodeHeight = Init.darHeight = Init.maxEncodeHeight = Format.SentHeight;
	Init.frameRateNum = Format.Fps;
	Init.frameRateDen = 1;
	Init.enablePTD = 1;
	Init.splitEncodeMode = NV_ENC_SPLIT_DISABLE_MODE;
	Init.bufferFormat = InputFormat = Format.bHdr ? NV_ENC_BUFFER_FORMAT_YUV420_10BIT : NV_ENC_BUFFER_FORMAT_NV12;
	Init.encodeConfig = &Config;
	if (!Ok(Nv.nvEncInitializeEncoder(Session, &Init), TEXT("initialise")))
	{
		return false;
	}

	if (!Ok(Device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(InputFence.GetInitReference())), TEXT("fence"))
		|| !Ok(Device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(OutputFence.GetInitReference())), TEXT("fence")))
	{
		return false;
	}
	const CD3DX12_HEAP_PROPERTIES OnGpu(D3D12_HEAP_TYPE_DEFAULT);
	const CD3DX12_HEAP_PROPERTIES ReadBack(D3D12_HEAP_TYPE_READBACK);
	const CD3DX12_RESOURCE_DESC Picture = CD3DX12_RESOURCE_DESC::Tex2D(Format.bHdr ? DXGI_FORMAT_P010 : DXGI_FORMAT_NV12, Format.SentWidth, Format.SentHeight, 1, 1);
	const uint32 BitsSize = Align(Format.SentWidth * Format.SentHeight * (Format.bHdr ? 6 : 3), 4);		// twice the raw frame, as NVIDIA's guide asks
	const CD3DX12_RESOURCE_DESC Bits = CD3DX12_RESOURCE_DESC::Buffer(BitsSize);
	for (int32 I = 0; I < NumPlaces; ++I)
	{
		FPlace& Place = Places[I];
		if (!Ok(Device->CreateCommittedResource(&OnGpu, D3D12_HEAP_FLAG_NONE, &Picture, D3D12_RESOURCE_STATE_COMMON, nullptr,
				IID_PPV_ARGS(Place.Nv12.GetInitReference())), TEXT("NV12 texture"))
			|| !Ok(Device->CreateCommittedResource(&ReadBack, D3D12_HEAP_FLAG_NONE, &Bits, D3D12_RESOURCE_STATE_COPY_DEST, nullptr,
				IID_PPV_ARGS(Place.Bits.GetInitReference())), TEXT("bitstream buffer")))
		{
			return false;
		}
		NV_ENC_REGISTER_RESOURCE In = {NV_ENC_REGISTER_RESOURCE_VER};
		In.resourceType = NV_ENC_INPUT_RESOURCE_TYPE_DIRECTX;
		In.width = Format.SentWidth;
		In.height = Format.SentHeight;
		In.resourceToRegister = Place.Nv12.GetReference();
		In.bufferFormat = InputFormat;
		In.bufferUsage = NV_ENC_INPUT_IMAGE;
		NV_ENC_REGISTER_RESOURCE Out = {NV_ENC_REGISTER_RESOURCE_VER};
		Out.resourceType = NV_ENC_INPUT_RESOURCE_TYPE_DIRECTX;
		Out.width = BitsSize;
		Out.height = 1;
		Out.resourceToRegister = Place.Bits.GetReference();
		Out.bufferFormat = NV_ENC_BUFFER_FORMAT_U8;
		Out.bufferUsage = NV_ENC_OUTPUT_BITSTREAM;
		if (!Ok(Nv.nvEncRegisterResource(Session, &In), TEXT("register picture")) || !Ok(Nv.nvEncRegisterResource(Session, &Out), TEXT("register bitstream")))
		{
			return false;
		}
		Place.Input = In.registeredResource;
		Place.Output = Out.registeredResource;
		Free.Enqueue(I);
	}
	return true;
}

/** The two messages of HDR10 in H.265's Annex D, big end first: the display it is made for (P3 in D65, to the peak) and the most light in it.
 *  The average of a frame is not known beforehand: 0 says so. */
static void SayHdr(int32 Peak, uint8 (&Mastering)[24], uint8 (&Levels)[4])
{
	uint8* At = Mastering;
	const auto Put = [&At](uint32 Value, int32 Bytes)
	{
		while (Bytes--)
		{
			*At++ = uint8(Value >> (8 * Bytes));
		}
	};
	for (const uint32 Value : {13250u, 34500u, 7500u, 3000u, 34000u, 16000u, 15635u, 16450u})		// green, blue, red, white: x and y in 1/50000
	{
		Put(Value, 2);
	}
	Put(Peak * 10000u, 4);
	Put(1u, 4);
	At = Levels;
	Put(Peak, 2);
	Put(0u, 2);
}

bool FSMEncoderCore::Encode(FPlace& Place, bool bKey, const FSMVideoFormat& Format, FSMVideoLink& Link)
{
	NV_ENC_MAP_INPUT_RESOURCE MapIn = {NV_ENC_MAP_INPUT_RESOURCE_VER};
	NV_ENC_MAP_INPUT_RESOURCE MapOut = {NV_ENC_MAP_INPUT_RESOURCE_VER};
	MapIn.registeredResource = Place.Input;
	MapOut.registeredResource = Place.Output;
	if (!Ok(Nv.nvEncMapInputResource(Session, &MapIn), TEXT("map picture")) || !Ok(Nv.nvEncMapInputResource(Session, &MapOut), TEXT("map bitstream")))
	{
		return false;
	}
	NV_ENC_INPUT_RESOURCE_D3D12 In = {NV_ENC_INPUT_RESOURCE_D3D12_VER};
	In.pInputBuffer = MapIn.mappedResource;
	In.inputFencePoint.version = NV_ENC_FENCE_POINT_D3D12_VER;
	In.inputFencePoint.pFence = InputFence.GetReference();
	In.inputFencePoint.waitValue = Place.Fence;
	In.inputFencePoint.bWait = 1;
	NV_ENC_OUTPUT_RESOURCE_D3D12 Out = {NV_ENC_OUTPUT_RESOURCE_D3D12_VER};
	Out.pOutputBuffer = MapOut.mappedResource;
	Out.outputFencePoint.version = NV_ENC_FENCE_POINT_D3D12_VER;
	Out.outputFencePoint.pFence = OutputFence.GetReference();
	Out.outputFencePoint.signalValue = ++NextOutput;
	Out.outputFencePoint.bSignal = 1;

	NV_ENC_PIC_PARAMS Picture = {NV_ENC_PIC_PARAMS_VER};
	Picture.pictureStruct = NV_ENC_PIC_STRUCT_FRAME;
	Picture.inputBuffer = &In;
	Picture.outputBitstream = &Out;
	Picture.bufferFmt = MapIn.mappedBufferFmt;
	Picture.inputWidth = Format.SentWidth;
	Picture.inputHeight = Format.SentHeight;
	Picture.inputTimeStamp = Place.Seq;
	if (bKey)
	{
		Picture.encodePicFlags = NV_ENC_PIC_FLAG_FORCEIDR | NV_ENC_PIC_FLAG_OUTPUT_SPSPPS;
	}
	uint8 Mastering[24], Levels[4];
	uint8 Gain[18] = {'S', 'M', 'A', 'q', 'u', 'a', 'r', 'i', 'u', 'm', '.', 'g', 'a', 'i', 'n', '1'};		// (stream_service/encode/hdr.py reads it)
	uint8 Panel[18] = {'S', 'M', 'A', 'q', 'u', 'a', 'r', 'i', 'u', 'm', '.', 'p', 'a', 'n', 'e', 'l'};
	NV_ENC_SEI_PAYLOAD Said[4];
	uint32 Num = 0;
	if (bKey && Format.bHdr)
	{
		SayHdr(Format.HdrPeak, Mastering, Levels);
		Said[Num++] = {sizeof(Mastering), 137, Mastering};
		Said[Num++] = {sizeof(Levels), 144, Levels};
	}
	if (Format.bHdr && Place.Gain < 0.9995f)
	{
		const uint32 Value = uint32(FMath::RoundToInt32(FMath::Clamp(Place.Gain, 0.f, 1.f) * 16383.f));
		Gain[16] = uint8(0x80 | Value >> 7);			// never a zero byte
		Gain[17] = uint8(0x80 | (Value & 0x7F));
		Said[Num++] = {sizeof(Gain), 5, Gain};
	}
	if (Place.Panel >= 0)
	{
		Panel[16] = uint8(0x80 | (Place.Panel >> 7 & 0x7F));
		Panel[17] = uint8(0x80 | (Place.Panel & 0x7F));
		Said[Num++] = {sizeof(Panel), 5, Panel};
	}
	if (Num)
	{
		Picture.codecPicParams.hevcPicParams.seiPayloadArray = Said;
		Picture.codecPicParams.hevcPicParams.seiPayloadArrayCnt = Num;
	}
	bool bGood = Ok(Nv.nvEncEncodePicture(Session, &Picture), TEXT("encode"));
	if (bGood)
	{
		NV_ENC_LOCK_BITSTREAM Bits = {NV_ENC_LOCK_BITSTREAM_VER};
		Bits.outputBitstream = &Out;
		bGood = Ok(Nv.nvEncLockBitstream(Session, &Bits), TEXT("lock bitstream"));
		if (bGood)
		{
			const bool bIsKey = Bits.pictureType == NV_ENC_PIC_TYPE_IDR;
			const uint32 Size = Bits.bitstreamSizeInBytes;
			if (Size <= SM::MaxPayload)
			{
				const SM::FHeader Header = {SM::Magic, SM::Version, SM::Video, uint16(bIsKey ? SM::Key : 0), Size, Place.Seq, Place.Time,
					uint16(Format.View), 0, Format.Epoch};
				TArray<uint8> Message;
				Message.SetNumUninitialized(sizeof(Header) + Size);
				FMemory::Memcpy(Message.GetData(), &Header, sizeof(Header));
				FMemory::Memcpy(Message.GetData() + sizeof(Header), Bits.bitstreamBufferPtr, Size);
				Link.Push(MoveTemp(Message), bIsKey);
			}
			bGood = Ok(Nv.nvEncUnlockBitstream(Session, Bits.outputBitstream), TEXT("unlock bitstream")) && Size <= SM::MaxPayload;
		}
	}
	Nv.nvEncUnmapInputResource(Session, MapIn.mappedResource);
	Nv.nvEncUnmapInputResource(Session, MapOut.mappedResource);
	return bGood;
}

// ---------------------------------------------------------------- the encoder's life

static FCriticalSection AllLock;
static TArray<FSMEncoder*> All;

TSharedRef<FSMEncoder, ESPMode::ThreadSafe> FSMEncoder::Create(const FIPv4Endpoint& Service, const FSMVideoFormat& Format)
{
	const TSharedRef<FSMEncoder, ESPMode::ThreadSafe> New = MakeShareable(new FSMEncoder(Service, Format));
	// the thread holds the encoder until it has finished, so nobody waits for it to close
	Async(EAsyncExecution::Thread, [New] { New->Run(); });
	return New;
}

FSMEncoder::FSMEncoder(const FIPv4Endpoint& Service, const FSMVideoFormat& InFormat)
	: Format(InFormat)
	, Link(MakeUnique<FSMVideoLink>(Service, InFormat))
	, Core(MakeUnique<FSMEncoderCore>())
{
	FScopeLock Hold(&AllLock);
	All.Add(this);
}

FSMEncoder::~FSMEncoder()
{
	{
		FScopeLock Hold(&AllLock);
		All.Remove(this);
	}
	FPlatformProcess::ReturnSynchEventToPool(DrawnEvent);
}

FString FSMEncoder::GetError() const
{
	return State == EState::Failed ? Error : FString();
}

void FSMEncoder::Run()
{
	const double Started = FPlatformTime::Seconds();
	BusySince = Started;
	bool bGood = Core->Open(Format);
	BusySince = 0.0;
	if (bGood)
	{
		UE_LOG(LogSMAquarium, Display, TEXT("view %d (%s): HEVC%s %dx%d, drawn at %dx%d, at %d, %.0f Mbit/s, encoder open in %.0f ms"), Format.View, *Format.Screen,
			Format.bHdr ? TEXT(" Main10 HDR") : TEXT(""),
			Format.SentWidth, Format.SentHeight, Format.Width, Format.Height, Format.Fps, Format.Bitrate / 1e6, (FPlatformTime::Seconds() - Started) * 1000.0);
		State = EState::Ready;
	}
	while (bGood && !(bClosing && Core->Taken == 0))
	{
		int32 Index;
		if (!Core->Drawn.Dequeue(Index))
		{
			DrawnEvent->Wait(100);
			continue;
		}
		FSMEncoderCore::FPlace& Place = Core->Places[Index];
		BusySince = FPlatformTime::Seconds();
		if (Core->InputFence->GetCompletedValue() < Place.Fence)
		{
			Core->InputFence->SetEventOnCompletion(Place.Fence, Core->FenceReached);
			if (WaitForSingleObject(Core->FenceReached, uint32(HangSeconds * 1000)) != WAIT_OBJECT_0)
			{
				SMDie(TEXT("the GPU did not finish a frame"));
			}
		}
		const double From = FPlatformTime::Seconds();
		bGood = Core->Encode(Place, Link->TakeKeyRequest(), Format, *Link);
		const float Ms = float((FPlatformTime::Seconds() - From) * 1000.0);
		EncodeMs = EncodeMs == 0.f ? Ms : FMath::Lerp(EncodeMs.load(), Ms, 0.05f);
		BusySince = 0.0;
		Core->GiveBack(Index);
	}
	if (!bGood)
	{
		Error = Core->Error;
		UE_LOG(LogSMAquarium, Error, TEXT("view %d: the encoder failed: %s"), Format.View, *Error);
		State = EState::Failed;
		// frames already on their way to the GPU still write into our textures
		while (!(bClosing && Core->Taken == 0))
		{
			int32 Index;
			while (Core->Drawn.Dequeue(Index))
			{
				Core->GiveBack(Index);
			}
			FPlatformProcess::Sleep(0.05f);
		}
		FPlatformProcess::Sleep(0.5f);
	}
	Link.Reset();
	BusySince = FPlatformTime::Seconds();
	Core.Reset();
	BusySince = 0.0;
}

bool FSMEncoder::TakePlace(double WaitMs)
{
	if (State != EState::Ready || bClosing)
	{
		return false;
	}
	const double Until = FPlatformTime::Seconds() + WaitMs / 1000.0;
	while (Held == INDEX_NONE)
	{
		int32 Index;
		if (Core->Free.Dequeue(Index))
		{
			Held = Index;
			++Core->Taken;
			break;
		}
		const double Left = Until - FPlatformTime::Seconds();
		if (Left <= 0.0)
		{
			return false;
		}
		Core->FreeEvent->Wait(FTimespan::FromSeconds(Left));
	}
	return true;
}

BEGIN_SHADER_PARAMETER_STRUCT(FSMCopyParameters, )
	RDG_TEXTURE_ACCESS(Luma, ERHIAccess::CopySrc)
	RDG_TEXTURE_ACCESS(Chroma, ERHIAccess::CopySrc)
END_SHADER_PARAMETER_STRUCT()

void FSMEncoder::Submit(FTextureRenderTargetResource* Picture, FIntPoint At, uint32 Seq, double WorldTime, float Gain,
	const TSharedPtr<const FSMPanel, ESPMode::ThreadSafe>& Panel)
{
	check(Held != INDEX_NONE);
	const int32 Index = Held;
	Held = INDEX_NONE;
	FSMEncoderCore::FPlace& Place = Core->Places[Index];
	Place.Seq = Seq;
	Place.Time = WorldTime;
	Place.Gain = Gain;
	Place.Panel = Format.bHdr && Panel ? Panel->Serial : -1;
	Place.Fence = ++Core->NextInput;

	ENQUEUE_RENDER_COMMAND(SMSubmit)([This = AsShared(), Picture, At, Index, &Place, Panel](FRHICommandListImmediate& RHICmdList)
	{
		{
			FRDGBuilder Graph(RHICmdList, RDG_EVENT_NAME("SMAquarium"));
			FRDGTextureRef Luma, Chroma;
			const FRDGTextureRef Drawn = RegisterExternalTexture(Graph, Picture->GetRenderTargetTexture(), TEXT("SM.Picture"));
			const FIntPoint Size(This->Format.Width, This->Format.Height);
			if (This->Format.bHdr)
			{
				SMAddP010Pass(Graph, Drawn, At, Size, FIntPoint(This->Format.SentWidth, This->Format.SentHeight), Place.Seq, Luma, Chroma);
				if (Panel)
				{
					SMAddPanelPass(Graph, *Panel, Luma, Chroma);
				}
			}
			else
			{
				SMAddNv12Pass(Graph, Drawn, At, Size, Place.Seq, Luma, Chroma);
			}
			FSMCopyParameters* Pass = Graph.AllocParameters<FSMCopyParameters>();
			Pass->Luma = Luma;
			Pass->Chroma = Chroma;
			// Unreal does not track NV12's second plane, so it never sees this texture: both planes are copied natively
			Graph.AddPass(RDG_EVENT_NAME("SM.CopyNv12"), Pass, ERDGPassFlags::Copy | ERDGPassFlags::NeverCull,
				[This, Luma, Chroma, Index, &Place](FRHICommandListImmediate& Cmd)
			{
				Cmd.EnqueueLambda([This, Planes = TStaticArray<FRHITexture*, 2>{Luma->GetRHI(), Chroma->GetRHI()}, Index, &Place](FRHICommandListImmediate& Exec)
				{
					ID3D12DynamicRHI* Rhi = GetID3D12DynamicRHI();
					Rhi->RHIFlushResourceBarriers(Exec, 0);
					ID3D12GraphicsCommandList* List = Rhi->RHIGetGraphicsCommandList(Exec, 0);
					ID3D12Resource* Nv12 = Place.Nv12.GetReference();
					const CD3DX12_RESOURCE_BARRIER ToCopy = CD3DX12_RESOURCE_BARRIER::Transition(Nv12, D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_STATE_COPY_DEST);
					List->ResourceBarrier(1, &ToCopy);
					for (uint32 Plane = 0; Plane < 2; ++Plane)
					{
						const CD3DX12_TEXTURE_COPY_LOCATION To(Nv12, Plane);
						const CD3DX12_TEXTURE_COPY_LOCATION From(Rhi->RHIGetResource(Planes[Plane]), 0);
						List->CopyTextureRegion(&To, 0, 0, 0, &From, nullptr);
					}
					const CD3DX12_RESOURCE_BARRIER ToCommon = CD3DX12_RESOURCE_BARRIER::Transition(Nv12, D3D12_RESOURCE_STATE_COPY_DEST, D3D12_RESOURCE_STATE_COMMON);
					List->ResourceBarrier(1, &ToCommon);
					Rhi->RHIFinishExternalComputeWork(Exec, 0, List);
					Rhi->RHISignalManualFence(Exec, This->Core->InputFence.GetReference(), Place.Fence);
					This->Core->Drawn.Enqueue(Index);
					This->DrawnEvent->Trigger();
				});
			});
			Graph.Execute();
		}
		RHICmdList.ImmediateFlush(EImmediateFlushType::DispatchToRHIThread, ERHISubmitFlags::SubmitToGPU);
	});
}

void FSMEncoder::Close()
{
	if (Held != INDEX_NONE)
	{
		Core->GiveBack(Held);
		Held = INDEX_NONE;
	}
	bClosing = true;
	DrawnEvent->Trigger();
}

void FSMEncoder::CheckForHang()
{
	FScopeLock Hold(&AllLock);
	const double Now = FPlatformTime::Seconds();
	for (const FSMEncoder* Encoder : All)
	{
		const double Since = Encoder->BusySince;
		if (Since > 0.0 && Now - Since > HangSeconds + 2.0)
		{
			SMDie(TEXT("the video encoder has stopped answering"));
		}
	}
}

bool FSMEncoder::WaitForAll(double Seconds)
{
	const double Until = FPlatformTime::Seconds() + Seconds;
	while (true)
	{
		{
			FScopeLock Hold(&AllLock);
			if (All.IsEmpty())
			{
				return true;
			}
		}
		if (FPlatformTime::Seconds() > Until)
		{
			return false;
		}
		FPlatformProcess::Sleep(0.01f);
	}
}
