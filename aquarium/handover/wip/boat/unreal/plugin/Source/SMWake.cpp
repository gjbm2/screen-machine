#include "SMWake.h"

#include "CommonRenderResources.h"
#include "DataDrivenShaderPlatformInfo.h"
#include "GlobalShader.h"
#include "HAL/IConsoleManager.h"
#include "ProfilingDebugging/RealtimeGPUProfiler.h"
#include "RenderGraphUtils.h"
#include "RHIStaticStates.h"
#include "ShaderCompilerCore.h"
#include "ShaderParameterStruct.h"
#include "SystemTextures.h"

DECLARE_GPU_STAT_NAMED(SMWake, TEXT("SMWake"));
DECLARE_GPU_STAT_NAMED(SMWakeWaves, TEXT("SMWakeWaves"));
DECLARE_GPU_STAT_NAMED(SMWakeWash, TEXT("SMWakeWash"));

static TAutoConsoleVariable<int32> CVarWake(TEXT("sm.Wake"), 1, TEXT("0: a boat makes no waves and no wash"));

static TAutoConsoleVariable<FString> CVarBoat(TEXT("sm.Wake.Boat"), TEXT(""), TEXT("x y yaw rps: a boat there (m into the scene, m to the right, degrees, propeller's turns a second) without the service, for tests. Empty: none"));

static constexpr int32 ParcelCount = 32768;		// a power of two; at most some 1500 a second for 20 s, and the oldest are long gone
static constexpr int32 WashLevels = 5;
static constexpr float MapM = 25.6f;			// SMWakeSample.ush
static constexpr float LingersFor = 50.f;		// s after the boat has gone: its last waves and bubbles

namespace
{
	class FWakeShader : public FGlobalShader
	{
	public:
		using FGlobalShader::FGlobalShader;
		static bool ShouldCompilePermutation(const FGlobalShaderPermutationParameters& Parameters)
		{
			return IsD3DPlatform(Parameters.Platform) && IsFeatureLevelSupported(Parameters.Platform, ERHIFeatureLevel::SM6);
		}
	};
}

#define WAKE_PASS(Define) \
	static void ModifyCompilationEnvironment(const FGlobalShaderPermutationParameters& Parameters, FShaderCompilerEnvironment& Out) \
	{ \
		Out.SetDefine(TEXT(#Define), 1); \
		Out.CompilerFlags.Add(CFLAG_AllowTypedUAVLoads); \
	}

BEGIN_SHADER_PARAMETER_STRUCT(FSMWakeBoat, )
	SHADER_PARAMETER(FVector2f, BoatAt)
	SHADER_PARAMETER(FVector2f, BoatAhead)
	SHADER_PARAMETER(FVector2f, Mid)
	SHADER_PARAMETER(float, Dt)
	SHADER_PARAMETER(float, OnFor)
	SHADER_PARAMETER(float, Rps)
	SHADER_PARAMETER(float, Turn)
	SHADER_PARAMETER(float, Push)
	SHADER_PARAMETER(float, Grow)
END_SHADER_PARAMETER_STRUCT()

BEGIN_SHADER_PARAMETER_STRUCT(FSMWakeSea, )
	SHADER_PARAMETER_RDG_TEXTURE(Texture2DArray, SeaMove)
	SHADER_PARAMETER_SAMPLER(SamplerState, MapSampler)
	SHADER_PARAMETER(FVector4f, Surge0)
	SHADER_PARAMETER(float, SwellPhase)
END_SHADER_PARAMETER_STRUCT()

class FSMWakeRideCS : public FWakeShader
{
	DECLARE_GLOBAL_SHADER(FSMWakeRideCS);
	SHADER_USE_PARAMETER_STRUCT(FSMWakeRideCS, FWakeShader);
	WAKE_PASS(RIDE)
	BEGIN_SHADER_PARAMETER_STRUCT(FParameters, )
		SHADER_PARAMETER_STRUCT_INCLUDE(FSMWakeBoat, Boat)
		SHADER_PARAMETER_STRUCT_INCLUDE(FSMWakeSea, Sea)
		SHADER_PARAMETER_RDG_BUFFER_UAV(RWStructuredBuffer<float4>, Ride)
	END_SHADER_PARAMETER_STRUCT()
};
IMPLEMENT_GLOBAL_SHADER(FSMWakeRideCS, "/Plugin/SMAquarium/Private/SMWake.usf", "RideCS", SF_Compute);

class FSMWakePressCS : public FWakeShader
{
	DECLARE_GLOBAL_SHADER(FSMWakePressCS);
	SHADER_USE_PARAMETER_STRUCT(FSMWakePressCS, FWakeShader);
	WAKE_PASS(PRESS)
	BEGIN_SHADER_PARAMETER_STRUCT(FParameters, )
		SHADER_PARAMETER_STRUCT_INCLUDE(FSMWakeBoat, Boat)
		SHADER_PARAMETER_STRUCT_INCLUDE(FSMWakeSea, Sea)
		SHADER_PARAMETER(uint32, Boils)
		SHADER_PARAMETER_ARRAY(FVector4f, Boil, [8])
		SHADER_PARAMETER_RDG_BUFFER_SRV(StructuredBuffer<float4>, Ride)
		SHADER_PARAMETER_RDG_BUFFER_UAV(RWStructuredBuffer<float4>, State)
		SHADER_PARAMETER_RDG_BUFFER_UAV(RWStructuredBuffer<float2>, Field)
	END_SHADER_PARAMETER_STRUCT()
};
IMPLEMENT_GLOBAL_SHADER(FSMWakePressCS, "/Plugin/SMAquarium/Private/SMWake.usf", "PressCS", SF_Compute);

class FSMWakeFftCS : public FWakeShader
{
	DECLARE_GLOBAL_SHADER(FSMWakeFftCS);
	SHADER_USE_PARAMETER_STRUCT(FSMWakeFftCS, FWakeShader);
	WAKE_PASS(FFT)
	BEGIN_SHADER_PARAMETER_STRUCT(FParameters, )
		SHADER_PARAMETER(uint32, AlongY)
		SHADER_PARAMETER_RDG_BUFFER_UAV(RWStructuredBuffer<float2>, Field)
	END_SHADER_PARAMETER_STRUCT()
};
IMPLEMENT_GLOBAL_SHADER(FSMWakeFftCS, "/Plugin/SMAquarium/Private/SMWake.usf", "FftCS", SF_Compute);

class FSMWakeTravelCS : public FWakeShader
{
	DECLARE_GLOBAL_SHADER(FSMWakeTravelCS);
	SHADER_USE_PARAMETER_STRUCT(FSMWakeTravelCS, FWakeShader);
	WAKE_PASS(TRAVEL)
	BEGIN_SHADER_PARAMETER_STRUCT(FParameters, )
		SHADER_PARAMETER_STRUCT_INCLUDE(FSMWakeBoat, Boat)
		SHADER_PARAMETER_RDG_BUFFER_SRV(StructuredBuffer<float2>, Was)
		SHADER_PARAMETER_RDG_BUFFER_UAV(RWStructuredBuffer<float2>, Field)
	END_SHADER_PARAMETER_STRUCT()
};
IMPLEMENT_GLOBAL_SHADER(FSMWakeTravelCS, "/Plugin/SMAquarium/Private/SMWake.usf", "TravelCS", SF_Compute);

class FSMWakeLandCS : public FWakeShader
{
	DECLARE_GLOBAL_SHADER(FSMWakeLandCS);
	SHADER_USE_PARAMETER_STRUCT(FSMWakeLandCS, FWakeShader);
	WAKE_PASS(LAND)
	BEGIN_SHADER_PARAMETER_STRUCT(FParameters, )
		SHADER_PARAMETER_RDG_BUFFER_SRV(StructuredBuffer<float2>, Field)
		SHADER_PARAMETER_RDG_BUFFER_UAV(RWStructuredBuffer<float4>, State)
	END_SHADER_PARAMETER_STRUCT()
};
IMPLEMENT_GLOBAL_SHADER(FSMWakeLandCS, "/Plugin/SMAquarium/Private/SMWake.usf", "LandCS", SF_Compute);

class FSMWakeUnpackCS : public FWakeShader
{
	DECLARE_GLOBAL_SHADER(FSMWakeUnpackCS);
	SHADER_USE_PARAMETER_STRUCT(FSMWakeUnpackCS, FWakeShader);
	WAKE_PASS(UNPACK)
	BEGIN_SHADER_PARAMETER_STRUCT(FParameters, )
		SHADER_PARAMETER_STRUCT_INCLUDE(FSMWakeBoat, Boat)
		SHADER_PARAMETER(float, Here)
		SHADER_PARAMETER(FVector2f, TrailAt)
		SHADER_PARAMETER(FVector2f, TrailAhead)
		SHADER_PARAMETER_RDG_BUFFER_SRV(StructuredBuffer<float4>, State)
		SHADER_PARAMETER_RDG_BUFFER_SRV(StructuredBuffer<float4>, Ride)
		SHADER_PARAMETER_RDG_TEXTURE_UAV(RWTexture2DArray<float4>, OutWake)
	END_SHADER_PARAMETER_STRUCT()
};
IMPLEMENT_GLOBAL_SHADER(FSMWakeUnpackCS, "/Plugin/SMAquarium/Private/SMWake.usf", "UnpackCS", SF_Compute);

class FSMWakeMipCS : public FWakeShader
{
	DECLARE_GLOBAL_SHADER(FSMWakeMipCS);
	SHADER_USE_PARAMETER_STRUCT(FSMWakeMipCS, FWakeShader);
	WAKE_PASS(MIP)
	BEGIN_SHADER_PARAMETER_STRUCT(FParameters, )
		SHADER_PARAMETER_RDG_TEXTURE_SRV(Texture2DArray<float4>, Finer)
		SHADER_PARAMETER_SAMPLER(SamplerState, FinerSampler)
		SHADER_PARAMETER_RDG_TEXTURE_UAV(RWTexture2DArray<float4>, Coarser)
		SHADER_PARAMETER(FVector2f, InvSize)
	END_SHADER_PARAMETER_STRUCT()
};
IMPLEMENT_GLOBAL_SHADER(FSMWakeMipCS, "/Plugin/SMAquarium/Private/SMWake.usf", "MipCS", SF_Compute);

class FSMWakeParcelsCS : public FWakeShader
{
	DECLARE_GLOBAL_SHADER(FSMWakeParcelsCS);
	SHADER_USE_PARAMETER_STRUCT(FSMWakeParcelsCS, FWakeShader);
	WAKE_PASS(PARCELS)
	BEGIN_SHADER_PARAMETER_STRUCT(FParameters, )
		SHADER_PARAMETER_STRUCT_INCLUDE(FSMWakeBoat, Boat)
		SHADER_PARAMETER(uint32, ParcelCount)
		SHADER_PARAMETER(uint32, EmitFrom)
		SHADER_PARAMETER(uint32, EmitCount)
		SHADER_PARAMETER(uint32, Seed)
		SHADER_PARAMETER(FVector3f, JetGust)
		SHADER_PARAMETER(float, Speed)
		SHADER_PARAMETER(FVector2f, TrailAt)
		SHADER_PARAMETER(FVector2f, TrailAhead)
		SHADER_PARAMETER_RDG_BUFFER_SRV(StructuredBuffer<float4>, Ride)
		SHADER_PARAMETER_RDG_BUFFER_UAV(RWStructuredBuffer<FParcel>, Parcels)
		SHADER_PARAMETER_RDG_TEXTURE_UAV(RWTexture2D<uint>, Splat)
	END_SHADER_PARAMETER_STRUCT()
};
IMPLEMENT_GLOBAL_SHADER(FSMWakeParcelsCS, "/Plugin/SMAquarium/Private/SMWake.usf", "ParcelsCS", SF_Compute);

class FSMWakeGatherCS : public FWakeShader
{
	DECLARE_GLOBAL_SHADER(FSMWakeGatherCS);
	SHADER_USE_PARAMETER_STRUCT(FSMWakeGatherCS, FWakeShader);
	WAKE_PASS(GATHER)
	BEGIN_SHADER_PARAMETER_STRUCT(FParameters, )
		SHADER_PARAMETER_RDG_TEXTURE(Texture2D<uint>, Splat)
		SHADER_PARAMETER_RDG_TEXTURE(Texture2D<float>, Wider)
		SHADER_PARAMETER_SAMPLER(SamplerState, WiderSampler)
		SHADER_PARAMETER(uint32, Level)
		SHADER_PARAMETER_RDG_TEXTURE_UAV(RWTexture2D<float>, OutHere)
	END_SHADER_PARAMETER_STRUCT()
};
IMPLEMENT_GLOBAL_SHADER(FSMWakeGatherCS, "/Plugin/SMAquarium/Private/SMWake.usf", "GatherCS", SF_Compute);

class FSMWakeKeepCS : public FWakeShader
{
	DECLARE_GLOBAL_SHADER(FSMWakeKeepCS);
	SHADER_USE_PARAMETER_STRUCT(FSMWakeKeepCS, FWakeShader);
	WAKE_PASS(KEEP)
	BEGIN_SHADER_PARAMETER_STRUCT(FParameters, )
		SHADER_PARAMETER_RDG_TEXTURE(Texture2D<float>, Gathered)
		SHADER_PARAMETER_RDG_TEXTURE_UAV(RWTexture2DArray<float4>, OutWash)
	END_SHADER_PARAMETER_STRUCT()
};
IMPLEMENT_GLOBAL_SHADER(FSMWakeKeepCS, "/Plugin/SMAquarium/Private/SMWake.usf", "KeepCS", SF_Compute);

// ---------------------------------------------------------------- the game thread's side

namespace
{
	/** The boat between frames. Its numbers are wip/boat/sim.py's. */
	class FHelm
	{
	public:
		TOptional<SMWake::FBoat> Boat;
		bool bTest = false;				// it is sm.Wake.Boat's
		SMWake::FMoment Last;
		float Gone = 0.f;				// s since it was last there
		float Owed = 0.f, OwedBoils = 0.f;
		float Gust = 0.f;				// of the bubbles: they come in bursts
		FRandomStream Random;

		float Normal()
		{
			const float R = FMath::Sqrt(-2.f * FMath::Loge(FMath::Max(Random.FRand(), 1e-6f)));
			return R * FMath::Cos(UE_TWO_PI * Random.FRand());
		}
	};
	FHelm Helm;
}

void SMWake::SetBoat(const FBoat* Boat)
{
	Helm.Boat = Boat ? TOptional<FBoat>(*Boat) : TOptional<FBoat>();
}

SMWake::FMoment SMWake::Move(float Dt, bool bJump)
{
	TArray<FString> Test;
	if (CVarBoat.GetValueOnGameThread().ParseIntoArrayWS(Test) == 4)
	{
		Helm.Boat = FBoat{FVector2f(FCString::Atof(*Test[0]), FCString::Atof(*Test[1])), FMath::DegreesToRadians(FCString::Atof(*Test[2])), FCString::Atof(*Test[3])};
		Helm.bTest = true;
	}
	else if (Helm.bTest)
	{
		Helm.Boat.Reset();
		Helm.bTest = false;
	}
	FMoment M = Helm.Last;
	M.bFresh = false;
	M.Boils.Reset();
	M.EmitCount = 0;
	M.bHere = Helm.Boat.IsSet() && CVarWake.GetValueOnGameThread() > 0;
	Helm.Gone = M.bHere ? 0.f : Helm.Gone + Dt;
	if (!M.bHere && (!M.bOn || bJump || Helm.Gone > LingersFor || CVarWake.GetValueOnGameThread() <= 0))
	{
		return Helm.Last = FMoment();
	}
	if (!M.bOn || bJump)
	{
		M = FMoment();
		M.bOn = M.bFresh = M.bHere = true;
		Helm.Owed = Helm.OwedBoils = Helm.Gust = 0.f;
		Helm.Random.Initialize(int32(FPlatformTime::Cycles()));
	}
	M.Steps = FMath::Clamp(FMath::CeilToInt(Dt / 0.034f), 1, 3);
	M.Dt = FMath::Clamp(Dt, 0.001f, 0.1f) / M.Steps;
	const float All = M.Dt * M.Steps;
	if (M.bHere)
	{
		const FBoat& B = *Helm.Boat;
		const FVector2f Was = M.At;
		M.At = B.At;
		M.Ahead = FVector2f(FMath::Cos(B.Yaw), FMath::Sin(B.Yaw));
		M.Speed = M.bFresh ? 0.f : FMath::Lerp(M.Speed, FMath::Clamp(FVector2f::DotProduct(M.At - Was, M.Ahead) / All, 0.f, 3.f), 0.1f);
		M.Rps = B.Rps;
		M.Turn = FMath::Fmod(M.Turn + UE_TWO_PI * M.Rps * All, UE_TWO_PI);
		if (M.Rps > 0.05f)
		{
			if (M.OnFor == 0.f)
			{
				// its wash hangs in one upright plane, from here along its way; these numbers must be exact as 16 bit floats
				M.TrailAt = FVector2f(FMath::RoundToFloat(M.At.X * 64.f), FMath::RoundToFloat(M.At.Y * 64.f)) / 64.f;
				M.TrailAhead = M.Ahead;
				M.bWash = true;
			}
			M.OnFor += All;
		}
		else
		{
			M.OnFor = 0.f;
		}
		// the map follows as far as the windows see, and then keeps the wake it has
		M.Mid = FVector2f(FMath::RoundToFloat(M.At.X * 10.f) / 10.f, FMath::RoundToFloat(FMath::Clamp(M.At.Y, -11.f, 11.f) * 10.f) / 10.f);
	}
	else
	{
		M.OnFor = M.Rps = 0.f;
	}
	M.Grow = FMath::Min(1.f, M.Grow + All / 4.f);
	M.Push = M.bHere ? FMath::Clamp((20.f - FMath::Abs(M.At.Y)) / 2.f, 0.f, 1.f) : 0.f;

	const float Engine = FMath::Clamp(M.OnFor / 2.5f, 0.f, 1.f);
	if (Engine > 0.f && M.Push > 0.f)
	{
		const FVector2f Right(-M.Ahead.Y, M.Ahead.X);
		Helm.OwedBoils += 28.f * Engine * All;
		for (; Helm.OwedBoils >= 1.f; Helm.OwedBoils -= 1.f)
		{
			if (M.Boils.Num() < 8)
			{
				const float Back = 2.9f - 1.6f * FMath::Loge(FMath::Max(Helm.Random.FRand(), 1e-4f)), Side = Helm.Normal() * (0.22f + 0.07f * Back);
				const FVector2f At = M.At - Back * M.Ahead + Side * Right;
				M.Boils.Add(FVector4f(At.X, At.Y, Helm.Random.FRandRange(0.14f, 0.34f), 0.012f * Helm.Normal() * FMath::Exp((2.9f - Back) / 3.f)));
			}
		}
	}
	if (Engine > 0.f && FMath::Abs(M.At.Y) < 17.f)
	{
		Helm.Gust += -Helm.Gust * All / 0.12f + Helm.Normal() * FMath::Sqrt(2.f * All / 0.12f) * 0.9f;
		Helm.Gust = FMath::Clamp(Helm.Gust, -3.f, 3.f);
		const FVector3f Push3(Helm.Normal(), Helm.Normal(), Helm.Normal());
		M.JetGust = M.JetGust * (1.f - FMath::Min(All / 0.35f, 1.f)) + Push3 * FMath::Sqrt(2.f * All / 0.35f);
		const float Settled = M.OnFor < 4.f ? 1.f : FMath::Max(0.45f, 1.f - (M.OnFor - 4.f) / 8.f);
		Helm.Owed += 2000.f * Engine * Settled * FMath::Exp(Helm.Gust - 0.4f) * All;
		M.EmitFrom = (M.EmitFrom + Helm.Last.EmitCount) % ParcelCount;
		M.EmitCount = uint32(FMath::Clamp(FMath::FloorToInt(Helm.Owed), 0, 4096));
		Helm.Owed -= FMath::FloorToFloat(Helm.Owed);
		M.Seed = Helm.Random.GetUnsignedInt();
	}
	else
	{
		M.EmitFrom = (M.EmitFrom + Helm.Last.EmitCount) % ParcelCount;
	}
	return Helm.Last = M;
}

// ---------------------------------------------------------------- the render thread's side

namespace
{
	class FKept : public FRenderResource
	{
	public:
		TRefCountPtr<FRDGPooledBuffer> State, Ride, Parcels;
		bool bStill = true;				// the maps hold no boat

		virtual void ReleaseRHI() override
		{
			State.SafeRelease();
			Ride.SafeRelease();
			Parcels.SafeRelease();
			bStill = true;
		}
	};
	TGlobalResource<FKept> Kept;
}

/** The buffer as the last frame left it, or a new one full of zeros. */
static FRDGBufferRef Take(FRDGBuilder& Graph, TRefCountPtr<FRDGPooledBuffer>& From, bool bFresh, uint32 Stride, uint32 Count, const TCHAR* Name)
{
	FRDGBufferRef Buffer;
	if (From.IsValid())
	{
		Buffer = Graph.RegisterExternalBuffer(From);
	}
	else
	{
		Buffer = Graph.CreateBuffer(FRDGBufferDesc::CreateStructuredDesc(Stride, Count), Name);
		Graph.QueueBufferExtraction(Buffer, &From);
		bFresh = true;
	}
	if (bFresh)
	{
		AddClearUAVPass(Graph, Graph.CreateUAV(Buffer), 0u);
	}
	return Buffer;
}

static void AddWakeMips(FRDGBuilder& Graph, FGlobalShaderMap* Shaders, FRDGTextureRef Texture, int32 Slices)
{
	for (int32 Mip = 1; Mip < Texture->Desc.NumMips; ++Mip)
	{
		const FIntPoint Size(FMath::Max(Texture->Desc.Extent.X >> Mip, 1), FMath::Max(Texture->Desc.Extent.Y >> Mip, 1));
		auto* Pass = Graph.AllocParameters<FSMWakeMipCS::FParameters>();
		Pass->Finer = Graph.CreateSRV(FRDGTextureSRVDesc::CreateForMipLevel(Texture, Mip - 1));
		Pass->FinerSampler = TStaticSamplerState<SF_Bilinear, AM_Wrap, AM_Wrap, AM_Wrap>::GetRHI();
		Pass->Coarser = Graph.CreateUAV(FRDGTextureUAVDesc(Texture, uint8(Mip)));
		Pass->InvSize = FVector2f(1.f / Size.X, 1.f / Size.Y);
		FComputeShaderUtils::AddPass(Graph, RDG_EVENT_NAME("Mip %d", Mip), TShaderMapRef<FSMWakeMipCS>(Shaders), Pass,
			FIntVector(FMath::DivideAndRoundUp(Size.X, 8), FMath::DivideAndRoundUp(Size.Y, 8), Slices));
	}
}

static void AddWakeFft(FRDGBuilder& Graph, FGlobalShaderMap* Shaders, FRDGBufferRef Field)
{
	for (uint32 AlongY = 0; AlongY < 2; ++AlongY)
	{
		auto* Pass = Graph.AllocParameters<FSMWakeFftCS::FParameters>();
		Pass->AlongY = AlongY;
		Pass->Field = Graph.CreateUAV(Field);
		FComputeShaderUtils::AddPass(Graph, RDG_EVENT_NAME("FFT %s", AlongY ? TEXT("y") : TEXT("x")), TShaderMapRef<FSMWakeFftCS>(Shaders), Pass, FIntVector(SMWake::Size / 2, 1, 1));
	}
}

/** The parcels move on, and what they are in the light's way is drawn from the side: each into the level its size belongs to, then the
 *  levels one into the next, coarse to fine. */
static void AddWash(FRDGBuilder& Graph, FGlobalShaderMap* Shaders, const SMWake::FMoment& M, const FSMWakeBoat& Boat, FRDGBufferRef Ride, FRDGTextureRef Wash)
{
	RDG_EVENT_SCOPE_STAT(Graph, SMWakeWash, "Wash");
	const FIntPoint Size(SMWake::WashWidth, SMWake::WashHeight);
	const FRDGBufferRef Parcels = Take(Graph, Kept.Parcels, M.bFresh, 40, ParcelCount, TEXT("SM.Wake.Parcels"));
	const FRDGTextureRef Splat = Graph.CreateTexture(FRDGTextureDesc::Create2D(FIntPoint(Size.X, Size.Y + Size.Y / 2), PF_R32_UINT, FClearValueBinding::None,
		TexCreate_UAV | TexCreate_ShaderResource), TEXT("SM.Wake.Splat"));
	const FRDGTextureUAVRef SplatUAV = Graph.CreateUAV(Splat);
	AddClearUAVPass(Graph, SplatUAV, 0u);
	{
		auto* Pass = Graph.AllocParameters<FSMWakeParcelsCS::FParameters>();
		Pass->Boat = Boat;
		Pass->Boat.Dt = M.Dt * M.Steps;
		Pass->ParcelCount = ParcelCount;
		Pass->EmitFrom = M.EmitFrom;
		Pass->EmitCount = M.EmitCount;
		Pass->Seed = M.Seed;
		Pass->JetGust = M.JetGust;
		Pass->Speed = M.Speed;
		Pass->TrailAt = M.TrailAt;
		Pass->TrailAhead = M.TrailAhead;
		Pass->Ride = Graph.CreateSRV(Ride);
		Pass->Parcels = Graph.CreateUAV(Parcels);
		Pass->Splat = SplatUAV;
		FComputeShaderUtils::AddPass(Graph, RDG_EVENT_NAME("Parcels"), TShaderMapRef<FSMWakeParcelsCS>(Shaders), Pass, FIntVector(ParcelCount / 64, 1, 1));
	}
	FRDGTextureRef Wider = GSystemTextures.GetBlackDummy(Graph);
	for (int32 Level = WashLevels - 1; Level >= 0; --Level)
	{
		const FIntPoint Here(Size.X >> Level, Size.Y >> Level);
		const FRDGTextureRef Out = Graph.CreateTexture(FRDGTextureDesc::Create2D(Here, PF_R16F, FClearValueBinding::None, TexCreate_UAV | TexCreate_ShaderResource), TEXT("SM.Wake.Gathered"));
		auto* Pass = Graph.AllocParameters<FSMWakeGatherCS::FParameters>();
		Pass->Splat = Splat;
		Pass->Wider = Wider;
		Pass->WiderSampler = TStaticSamplerState<SF_Bilinear, AM_Clamp, AM_Clamp, AM_Clamp>::GetRHI();
		Pass->Level = uint32(Level);
		Pass->OutHere = Graph.CreateUAV(Out);
		FComputeShaderUtils::AddPass(Graph, RDG_EVENT_NAME("Gather %d", Level), TShaderMapRef<FSMWakeGatherCS>(Shaders), Pass, FComputeShaderUtils::GetGroupCount(Here, 8));
		Wider = Out;
	}
	auto* Pass = Graph.AllocParameters<FSMWakeKeepCS::FParameters>();
	Pass->Gathered = Wider;
	Pass->OutWash = Graph.CreateUAV(Wash);
	FComputeShaderUtils::AddPass(Graph, RDG_EVENT_NAME("Keep"), TShaderMapRef<FSMWakeKeepCS>(Shaders), Pass, FIntVector(Size.X / 8, Size.Y / 8, 1));
	AddWakeMips(Graph, Shaders, Wash, 1);
}

void SMWake::Draw(FRDGBuilder& Graph, FGlobalShaderMap* Shaders, const FMoment& M, FRDGTextureRef SeaMove, const FVector4f& Surge0, float SwellPhase,
	FRDGTextureRef Wake, FRDGTextureRef WakeBefore, FRDGTextureRef Wash)
{
	if (!M.bOn)
	{
		if (!Kept.bStill)
		{
			for (const FRDGTextureRef Texture : {Wake, WakeBefore, Wash})
			{
				for (int32 Mip = 0; Mip < Texture->Desc.NumMips; ++Mip)
				{
					AddClearUAVPass(Graph, Graph.CreateUAV(FRDGTextureUAVDesc(Texture, uint8(Mip))), FLinearColor(0.f, 0.f, 0.f, 0.f));
				}
			}
			Kept.State.SafeRelease();
			Kept.Ride.SafeRelease();
			Kept.Parcels.SafeRelease();
			Kept.bStill = true;
		}
		return;
	}
	RDG_EVENT_SCOPE_STAT(Graph, SMWake, "SMWake");
	Kept.bStill = false;
	FRHICopyTextureInfo Whole;
	Whole.NumMips = uint32(Wake->Desc.NumMips);
	Whole.NumSlices = Wake->Desc.ArraySize;
	if (!M.bFresh)
	{
		AddCopyTexturePass(Graph, Wake, WakeBefore, Whole);
	}

	FSMWakeBoat Boat;
	Boat.BoatAt = M.At;
	Boat.BoatAhead = M.Ahead;
	Boat.Mid = M.Mid;
	Boat.Dt = M.Dt;
	Boat.OnFor = M.OnFor;
	Boat.Rps = M.Rps;
	Boat.Turn = M.Turn;
	Boat.Push = M.Push;
	Boat.Grow = M.Grow;
	FSMWakeSea Sea;
	Sea.SeaMove = SeaMove;
	Sea.MapSampler = TStaticSamplerState<SF_Trilinear, AM_Wrap, AM_Wrap, AM_Wrap>::GetRHI();
	Sea.Surge0 = Surge0;
	Sea.SwellPhase = SwellPhase;

	const uint32 Cells = Size * Size;
	const FRDGBufferRef State = Take(Graph, Kept.State, M.bFresh, sizeof(FVector4f), Cells, TEXT("SM.Wake.State"));
	const FRDGBufferRef Ride = Take(Graph, Kept.Ride, M.bFresh, sizeof(FVector4f), 2, TEXT("SM.Wake.Ride"));
	{
		RDG_EVENT_SCOPE_STAT(Graph, SMWakeWaves, "Waves");
		const FIntVector Groups(Size / 8, Size / 8, 1);
		for (int32 Step = 0; Step < M.Steps; ++Step)
		{
			const FRDGBufferRef There = Graph.CreateBuffer(FRDGBufferDesc::CreateStructuredDesc(sizeof(FVector2f), Cells), TEXT("SM.Wake.There"));
			const FRDGBufferRef Back = Graph.CreateBuffer(FRDGBufferDesc::CreateStructuredDesc(sizeof(FVector2f), Cells), TEXT("SM.Wake.Back"));
			if (M.bHere)
			{
				auto* Pass = Graph.AllocParameters<FSMWakeRideCS::FParameters>();
				Pass->Boat = Boat;
				Pass->Sea = Sea;
				Pass->Ride = Graph.CreateUAV(Ride);
				FComputeShaderUtils::AddPass(Graph, RDG_EVENT_NAME("Ride"), TShaderMapRef<FSMWakeRideCS>(Shaders), Pass, FIntVector(1, 1, 1));
			}
			{
				auto* Pass = Graph.AllocParameters<FSMWakePressCS::FParameters>();
				Pass->Boat = Boat;
				Pass->Sea = Sea;
				Pass->Boils = Step ? 0u : uint32(M.Boils.Num());
				for (int32 I = 0; I < 8; ++I)
				{
					Pass->Boil[I] = M.Boils.IsValidIndex(I) ? M.Boils[I] : FVector4f(0.f, 0.f, 1.f, 0.f);
				}
				Pass->Ride = Graph.CreateSRV(Ride);
				Pass->State = Graph.CreateUAV(State);
				Pass->Field = Graph.CreateUAV(There);
				FComputeShaderUtils::AddPass(Graph, RDG_EVENT_NAME("Press"), TShaderMapRef<FSMWakePressCS>(Shaders), Pass, Groups);
			}
			AddWakeFft(Graph, Shaders, There);
			{
				auto* Pass = Graph.AllocParameters<FSMWakeTravelCS::FParameters>();
				Pass->Boat = Boat;
				Pass->Was = Graph.CreateSRV(There);
				Pass->Field = Graph.CreateUAV(Back);
				FComputeShaderUtils::AddPass(Graph, RDG_EVENT_NAME("Travel"), TShaderMapRef<FSMWakeTravelCS>(Shaders), Pass, Groups);
			}
			AddWakeFft(Graph, Shaders, Back);
			{
				auto* Pass = Graph.AllocParameters<FSMWakeLandCS::FParameters>();
				Pass->Field = Graph.CreateSRV(Back);
				Pass->State = Graph.CreateUAV(State);
				FComputeShaderUtils::AddPass(Graph, RDG_EVENT_NAME("Land"), TShaderMapRef<FSMWakeLandCS>(Shaders), Pass, Groups);
			}
		}
		auto* Pass = Graph.AllocParameters<FSMWakeUnpackCS::FParameters>();
		Pass->Boat = Boat;
		Pass->Here = M.bHere ? 1.f : 0.f;
		Pass->TrailAt = M.TrailAt;
		Pass->TrailAhead = M.TrailAhead;
		Pass->State = Graph.CreateSRV(State);
		Pass->Ride = Graph.CreateSRV(Ride);
		Pass->OutWake = Graph.CreateUAV(Wake);
		FComputeShaderUtils::AddPass(Graph, RDG_EVENT_NAME("Unpack"), TShaderMapRef<FSMWakeUnpackCS>(Shaders), Pass, Groups);
		AddWakeMips(Graph, Shaders, Wake, 2);		// the third slice is numbers, not a picture
	}
	if (M.bFresh)
	{
		AddCopyTexturePass(Graph, Wake, WakeBefore, Whole);
	}
	if (M.bWash)
	{
		AddWash(Graph, Shaders, M, Boat, Ride, Wash);
	}
}
