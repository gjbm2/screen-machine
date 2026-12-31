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

static TAutoConsoleVariable<FString> CVarBoat(TEXT("sm.Wake.Boat"), TEXT(""), TEXT("x y yaw rps: a boat there (m into the scene, m to the right, degrees, propeller's turns a second) without the service, for tests; colons do for the spaces. Empty: none"));

static constexpr int32 ParcelCount = 262144;		// a power of two; some 19,000 a second at first and 13,000 later; the oldest go first, after 15 s or more
static constexpr int32 WashLevels = 5, WashSlices = 4, WashModes = 24;
static constexpr int32 BodyWidth = SMWake::WashWidth / 2, BodyHeight = SMWake::WashHeight / 2;	// the parcels are gathered at half the picture's size; the grain is not
static constexpr int32 ShadeWidth = BodyWidth / 4, ShadeRows = BodyHeight / 4 + 1;
static constexpr float MapM = 25.6f;			// SMWakeSample.ush
static constexpr float WashMiddle = -9.f + 0.5f * 28.672f;	// SMWakeSample.ush: of the wash's picture, along the trail from its origin
static constexpr float LingersFor = 50.f;		// s after the boat has gone: its last waves and bubbles

/** The eddies: wave vector (1/m), phase, and the way each one blows, across it. wash.py modes() made them (wip/boat); a longer list than a rule. */
static const float Eddies[WashModes][7] = {
	{0.0073f, 1.7683f, -1.6227f, 5.7977f, -0.8817f, -0.3170f, -0.3494f},
	{-1.7482f, -0.8925f, -1.9466f, 0.4317f, 0.1319f, 0.8508f, -0.5086f},
	{0.1340f, 2.9864f, -1.0968f, 2.7017f, -0.3632f, -0.3068f, -0.8798f},
	{-2.6238f, 2.0714f, 1.5092f, 3.2641f, 0.6860f, 0.6797f, 0.2596f},
	{0.4754f, -4.1959f, -0.1319f, 5.9747f, 0.0724f, -0.0231f, 0.9971f},
	{2.1401f, -4.1374f, -1.4085f, 1.5770f, 0.7216f, 0.5264f, -0.4497f},
	{-3.6194f, -2.4549f, -3.5062f, 5.0643f, -0.7585f, 0.2734f, 0.5916f},
	{-1.1523f, -6.2123f, 1.3296f, 4.2503f, 0.4663f, -0.2670f, -0.8434f},
	{0.4610f, -0.5498f, -7.4024f, 4.5055f, -0.3199f, -0.9461f, 0.0503f},
	{-8.3507f, -0.7519f, 1.7565f, 3.9559f, -0.1081f, 0.9900f, -0.0904f},
	{-8.0394f, -2.5102f, -5.1412f, 6.1043f, -0.5793f, 0.3201f, 0.7496f},
	{-5.8952f, 7.7323f, -5.8857f, 2.0902f, -0.5560f, -0.7285f, -0.4002f},
	{-0.4016f, 10.9220f, -7.2073f, 2.5024f, -0.9251f, -0.2323f, -0.3004f},
	{-9.9348f, 9.8247f, 5.6728f, 1.2749f, -0.6726f, -0.2860f, -0.6825f},
	{-11.6209f, 0.7223f, 12.8899f, 0.3186f, -0.7350f, -0.1853f, -0.6523f},
	{-17.4510f, 9.6934f, 1.3463f, 1.3377f, -0.0626f, -0.2470f, 0.9670f},
	{-6.6152f, 20.6293f, 7.8608f, 5.7519f, -0.7283f, 0.0274f, -0.6847f},
	{-23.8863f, 1.4841f, 11.4859f, 5.2788f, -0.3773f, 0.3981f, -0.8361f},
	{-8.1114f, 29.3427f, -2.8581f, 0.7062f, 0.6559f, 0.1086f, -0.7470f},
	{13.6340f, 29.3937f, -13.8060f, 3.7935f, -0.2714f, 0.5094f, 0.8166f},
	{15.7983f, -36.0318f, 9.8978f, 3.0108f, 0.7425f, 0.4594f, 0.4874f},
	{-41.5410f, -20.2703f, -6.8651f, 3.7364f, -0.1317f, 0.5494f, -0.8251f},
	{24.5881f, 31.3306f, -36.2086f, 4.1422f, 0.0312f, 0.7452f, 0.6661f},
	{-21.9900f, 17.9017f, -55.1359f, 1.9267f, 0.7172f, -0.5261f, -0.4569f},
};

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
		SHADER_PARAMETER(float, Here)
		SHADER_PARAMETER(FVector2f, TrailAt)
		SHADER_PARAMETER(FVector2f, TrailAhead)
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
		SHADER_PARAMETER(float, Side)
		SHADER_PARAMETER_RDG_TEXTURE(Texture2DArray<float>, Shade)
		SHADER_PARAMETER_SAMPLER(SamplerState, ShadeSampler)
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
		SHADER_PARAMETER(float, Side)
		SHADER_PARAMETER_ARRAY(FVector4f, EddyWave, [WashModes])
		SHADER_PARAMETER_ARRAY(FVector4f, EddyWay, [WashModes])
		SHADER_PARAMETER_RDG_BUFFER_SRV(StructuredBuffer<float4>, Ride)
		SHADER_PARAMETER_RDG_BUFFER_UAV(RWStructuredBuffer<FParcel>, Parcels)
		SHADER_PARAMETER_RDG_TEXTURE_UAV(RWTexture2D<uint>, Splat)
		SHADER_PARAMETER_RDG_TEXTURE_UAV(RWTexture2D<uint>, Grain)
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
		SHADER_PARAMETER_RDG_TEXTURE(Texture2DArray<float>, Wider)
		SHADER_PARAMETER_SAMPLER(SamplerState, WiderSampler)
		SHADER_PARAMETER(uint32, Level)
		SHADER_PARAMETER_RDG_TEXTURE_UAV(RWTexture2DArray<float>, OutHere)
	END_SHADER_PARAMETER_STRUCT()
};
IMPLEMENT_GLOBAL_SHADER(FSMWakeGatherCS, "/Plugin/SMAquarium/Private/SMWake.usf", "GatherCS", SF_Compute);

class FSMWakeShadeCS : public FWakeShader
{
	DECLARE_GLOBAL_SHADER(FSMWakeShadeCS);
	SHADER_USE_PARAMETER_STRUCT(FSMWakeShadeCS, FWakeShader);
	WAKE_PASS(SHADE)
	BEGIN_SHADER_PARAMETER_STRUCT(FParameters, )
		SHADER_PARAMETER_RDG_TEXTURE(Texture2DArray<float>, Gathered)
		SHADER_PARAMETER_SAMPLER(SamplerState, GatheredSampler)
		SHADER_PARAMETER_RDG_TEXTURE_UAV(RWTexture2DArray<float>, OutShade)
	END_SHADER_PARAMETER_STRUCT()
};
IMPLEMENT_GLOBAL_SHADER(FSMWakeShadeCS, "/Plugin/SMAquarium/Private/SMWake.usf", "ShadeCS", SF_Compute);

class FSMWakeMarchCS : public FWakeShader
{
	DECLARE_GLOBAL_SHADER(FSMWakeMarchCS);
	SHADER_USE_PARAMETER_STRUCT(FSMWakeMarchCS, FWakeShader);
	WAKE_PASS(MARCH)
	BEGIN_SHADER_PARAMETER_STRUCT(FParameters, )
		SHADER_PARAMETER_RDG_TEXTURE(Texture2DArray<float>, Gathered)
		SHADER_PARAMETER_RDG_TEXTURE(Texture2D<uint>, Grain)
		SHADER_PARAMETER_RDG_TEXTURE(Texture2DArray<float>, Shade)
		SHADER_PARAMETER_SAMPLER(SamplerState, ShadeSampler)
		SHADER_PARAMETER_RDG_TEXTURE_UAV(RWTexture2DArray<float4>, OutWash)
	END_SHADER_PARAMETER_STRUCT()
};
IMPLEMENT_GLOBAL_SHADER(FSMWakeMarchCS, "/Plugin/SMAquarium/Private/SMWake.usf", "MarchCS", SF_Compute);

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
	FString Asked = CVarBoat.GetValueOnGameThread();
	Asked.ReplaceCharInline(TEXT(':'), TEXT(' '));
	if (Asked.ParseIntoArrayWS(Test) == 4)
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
	// a picture that stood still for some seconds goes on where it was: a wash that vanishes is seen. Only a boat that is somewhere else starts afresh
	bJump = bJump && (Dt <= 0.f || Dt > 30.f || (M.bOn && M.bHere && FVector2f::Distance(Helm.Boat->At, M.At) > 3.f));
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
		M.Turn = FMath::Fmod(M.Turn + UE_TWO_PI * M.Rps * All, 100 * UE_TWO_PI);	// a hundred turns: the wash's clumps repeat after that and no sooner
		if (M.Rps > 0.05f)
		{
			if (M.OnFor == 0.f)
			{
				// its wash hangs in one upright plane, along its way from here. The jet is thrown 20 m back and the picture is 28.7 m long, so it is not
				// hung on the boat: its middle stands before the windows' middle. They see 12 m to each side at the most, and never its ends
				const float ToMiddle = FMath::Abs(M.Ahead.Y) > 0.5f ? -M.At.Y / M.Ahead.Y : WashMiddle;
				const FVector2f Origin = (M.At + M.Ahead * (ToMiddle - WashMiddle)) * 64.f;
				M.TrailAt = FVector2f(FMath::RoundToFloat(Origin.X), FMath::RoundToFloat(Origin.Y)) / 64.f;		// must be exact as 16 bit floats
				M.TrailAhead = M.Ahead;
				M.Side = M.Ahead.Y > 0.f ? 1.f : -1.f;		// the windows look along +X
				M.bWash = true;
			}
			M.OnFor += All;
		}
		else
		{
			M.OnFor = 0.f;
		}
		// the map follows a little, and then no further than it must to hold the boat: what it lets go of is gone, and that may be in the other window
		const float Out = FMath::Abs(M.At.Y), MidY = FMath::Max(FMath::Min(Out, 4.f), Out - 10.f) * FMath::Sign(M.At.Y);
		M.Mid = FVector2f(FMath::RoundToFloat(M.At.X * 10.f) / 10.f, FMath::RoundToFloat(MidY * 10.f) / 10.f);
	}
	else
	{
		M.OnFor = M.Rps = 0.f;
	}
	M.Stirred += All;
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
		Helm.Gust += -Helm.Gust * All / 0.18f + Helm.Normal() * FMath::Sqrt(2.f * All / 0.18f) * 0.30f;
		Helm.Gust = FMath::Clamp(Helm.Gust, -2.f, 2.f);
		const FVector3f Push3(Helm.Normal(), Helm.Normal(), Helm.Normal());
		M.JetGust = M.JetGust * (1.f - FMath::Min(All / 0.35f, 1.f)) + Push3 * FMath::Sqrt(2.f * All / 0.35f);
		const float Settled = M.OnFor < 4.f ? 1.f : FMath::Max(0.7f, 1.f - (M.OnFor - 4.f) / 12.f);
		Helm.Owed += 19000.f * FMath::Min(M.OnFor / 0.8f, 1.f) * Settled * FMath::Exp(Helm.Gust - 0.05f) * All;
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
	}
	if (bFresh || !From.IsValid())
	{
		AddClearUAVPass(Graph, Graph.CreateUAV(Buffer), 0u);
	}
	if (!From.IsValid())
	{
		Graph.QueueBufferExtraction(Buffer, &From);			// only now: something has been written to it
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

/** The parcels move on, and are drawn from the side into slices across the trail: each into the level its size belongs to, then the levels one
 *  into the next, coarse to fine. The slices are lit from above and laid over each other. Returns how much bubble the light has come through. */
static FRDGTextureRef AddWash(FRDGBuilder& Graph, FGlobalShaderMap* Shaders, const SMWake::FMoment& M, const FSMWakeBoat& Boat, FRDGBufferRef Ride, FRDGTextureRef Wash)
{
	RDG_EVENT_SCOPE_STAT(Graph, SMWakeWash, "Wash");
	const FIntPoint Size(BodyWidth, BodyHeight), Picture(SMWake::WashWidth, SMWake::WashHeight);
	const FRDGBufferRef Parcels = Take(Graph, Kept.Parcels, M.bFresh, 48, ParcelCount, TEXT("SM.Wake.Parcels"));
	const FRDGTextureRef Splat = Graph.CreateTexture(FRDGTextureDesc::Create2D(FIntPoint(Size.X, (Size.Y + Size.Y / 2) * WashSlices), PF_R32_UINT, FClearValueBinding::None,
		TexCreate_UAV | TexCreate_ShaderResource), TEXT("SM.Wake.Splat"));
	const FRDGTextureRef Grain = Graph.CreateTexture(FRDGTextureDesc::Create2D(Picture, PF_R32_UINT, FClearValueBinding::None, TexCreate_UAV | TexCreate_ShaderResource), TEXT("SM.Wake.Grain"));
	const FRDGTextureUAVRef SplatUAV = Graph.CreateUAV(Splat), GrainUAV = Graph.CreateUAV(Grain);
	AddClearUAVPass(Graph, SplatUAV, 0u);
	AddClearUAVPass(Graph, GrainUAV, 0u);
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
		Pass->Side = M.Side;
		for (int32 I = 0; I < WashModes; ++I)
		{
			const float* E = Eddies[I];
			const float K = FVector3f(E[0], E[1], E[2]).Size();
			Pass->EddyWave[I] = FVector4f(E[0], E[1], E[2], FMath::Fmod(E[3] + 1.1f * FMath::Pow(K, 0.67f) * M.Stirred, UE_TWO_PI));
			Pass->EddyWay[I] = FVector4f(E[4], E[5], E[6], K);
		}
		Pass->Ride = Graph.CreateSRV(Ride);
		Pass->Parcels = Graph.CreateUAV(Parcels);
		Pass->Splat = SplatUAV;
		Pass->Grain = GrainUAV;
		FComputeShaderUtils::AddPass(Graph, RDG_EVENT_NAME("Parcels"), TShaderMapRef<FSMWakeParcelsCS>(Shaders), Pass, FIntVector(ParcelCount / 64, 1, 1));
	}
	const auto Smooth = TStaticSamplerState<SF_Bilinear, AM_Clamp, AM_Clamp, AM_Clamp>::GetRHI();
	const auto Sheets = [&Graph](FIntPoint Extent, const TCHAR* Name)
	{
		return Graph.CreateTexture(FRDGTextureDesc::Create2DArray(Extent, PF_R16F, FClearValueBinding::None, TexCreate_UAV | TexCreate_ShaderResource, WashSlices), Name);
	};
	FRDGTextureRef Wider = GSystemTextures.GetBlackArrayDummy(Graph);
	for (int32 Level = WashLevels - 1; Level >= 0; --Level)
	{
		const FIntPoint Here(Size.X >> Level, Size.Y >> Level);
		const FRDGTextureRef Out = Sheets(Here, TEXT("SM.Wake.Gathered"));
		auto* Pass = Graph.AllocParameters<FSMWakeGatherCS::FParameters>();
		Pass->Splat = Splat;
		Pass->Wider = Wider;
		Pass->WiderSampler = Smooth;
		Pass->Level = uint32(Level);
		Pass->OutHere = Graph.CreateUAV(Out);
		FComputeShaderUtils::AddPass(Graph, RDG_EVENT_NAME("Gather %d", Level), TShaderMapRef<FSMWakeGatherCS>(Shaders), Pass,
			FIntVector(FMath::DivideAndRoundUp(Here.X, 8), FMath::DivideAndRoundUp(Here.Y, 8), WashSlices));
		Wider = Out;
	}
	const FRDGTextureRef Shade = Sheets(FIntPoint(ShadeWidth, ShadeRows), TEXT("SM.Wake.Shade"));
	{
		auto* Pass = Graph.AllocParameters<FSMWakeShadeCS::FParameters>();
		Pass->Gathered = Wider;
		Pass->GatheredSampler = Smooth;
		Pass->OutShade = Graph.CreateUAV(Shade);
		FComputeShaderUtils::AddPass(Graph, RDG_EVENT_NAME("Shade"), TShaderMapRef<FSMWakeShadeCS>(Shaders), Pass, FIntVector(1, 1, 1));
	}
	auto* Pass = Graph.AllocParameters<FSMWakeMarchCS::FParameters>();
	Pass->Gathered = Wider;
	Pass->Grain = Grain;
	Pass->Shade = Shade;
	Pass->ShadeSampler = Smooth;
	Pass->OutWash = Graph.CreateUAV(Wash);
	FComputeShaderUtils::AddPass(Graph, RDG_EVENT_NAME("March"), TShaderMapRef<FSMWakeMarchCS>(Shaders), Pass, FIntVector(Picture.X / 8, Picture.Y / 8, 1));
	AddWakeMips(Graph, Shaders, Wash, 1);
	return Shade;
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
	const FRDGBufferRef Ride = Take(Graph, Kept.Ride, M.bFresh, sizeof(FVector4f), 2 + 64 / 4, TEXT("SM.Wake.Ride"));
	{
		RDG_EVENT_SCOPE_STAT(Graph, SMWakeWaves, "Waves");
		const FIntVector Groups(Size / 8, Size / 8, 1);
		for (int32 Step = 0; Step < M.Steps; ++Step)
		{
			const FRDGBufferRef There = Graph.CreateBuffer(FRDGBufferDesc::CreateStructuredDesc(sizeof(FVector2f), Cells), TEXT("SM.Wake.There"));
			const FRDGBufferRef Back = Graph.CreateBuffer(FRDGBufferDesc::CreateStructuredDesc(sizeof(FVector2f), Cells), TEXT("SM.Wake.Back"));
			if (M.bHere || M.bWash)
			{
				auto* Pass = Graph.AllocParameters<FSMWakeRideCS::FParameters>();
				Pass->Boat = Boat;
				Pass->Sea = Sea;
				Pass->Here = M.bHere ? 1.f : 0.f;
				Pass->TrailAt = M.TrailAt;
				Pass->TrailAhead = M.TrailAhead;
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
	}
	const FRDGTextureRef Shade = M.bWash ? AddWash(Graph, Shaders, M, Boat, Ride, Wash) : GSystemTextures.GetBlackArrayDummy(Graph);
	{
		RDG_EVENT_SCOPE_STAT(Graph, SMWakeWaves, "Maps");
		auto* Pass = Graph.AllocParameters<FSMWakeUnpackCS::FParameters>();
		Pass->Boat = Boat;
		Pass->Here = M.bHere ? 1.f : 0.f;
		Pass->TrailAt = M.TrailAt;
		Pass->TrailAhead = M.TrailAhead;
		Pass->Side = M.Side;
		Pass->Shade = Shade;
		Pass->ShadeSampler = TStaticSamplerState<SF_Bilinear, AM_Clamp, AM_Clamp, AM_Clamp>::GetRHI();
		Pass->State = Graph.CreateSRV(State);
		Pass->Ride = Graph.CreateSRV(Ride);
		Pass->OutWake = Graph.CreateUAV(Wake);
		FComputeShaderUtils::AddPass(Graph, RDG_EVENT_NAME("Unpack"), TShaderMapRef<FSMWakeUnpackCS>(Shaders), Pass, FIntVector(Size / 8, Size / 8, 1));
		AddWakeMips(Graph, Shaders, Wake, 2);		// the third slice is numbers, not a picture
	}
	if (M.bFresh)
	{
		AddCopyTexturePass(Graph, Wake, WakeBefore, Whole);
	}
}
