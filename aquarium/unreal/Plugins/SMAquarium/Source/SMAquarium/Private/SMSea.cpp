// The sea's passes. The spectrum and its transform are ported from GodotOceanWaves (https://github.com/2Retr0/GodotOceanWaves,
// wave_generator.gd). MIT License, Copyright (c) 2024 Ethan Truong; the full notice is in Shaders/Private/SMSea.LICENSE.txt.
#include "SMSea.h"

#include "CommonRenderResources.h"
#include "DataDrivenShaderPlatformInfo.h"
#include "Engine/World.h"
#include "GlobalShader.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Misc/FileHelper.h"
#include "PipelineStateCache.h"
#include "ProfilingDebugging/RealtimeGPUProfiler.h"
#include "RenderGraphUtils.h"
#include "RHIStaticStates.h"
#include "ShaderCompilerCore.h"
#include "ShaderParameterStruct.h"
#include "SMProtocol.h"
#include "SMSubsystem.h"
#include "SMWake.h"
#include "UObject/UObjectIterator.h"

DECLARE_GPU_STAT_NAMED(SMSea, TEXT("SMSea"));
DECLARE_GPU_STAT_NAMED(SMSeaWaves, TEXT("SMSeaWaves"));
DECLARE_GPU_STAT_NAMED(SMSeaBend, TEXT("SMSeaBend"));
DECLARE_GPU_STAT_NAMED(SMSeaDraw, TEXT("SMSeaDraw"));
DECLARE_GPU_STAT_NAMED(SMSeaResolve, TEXT("SMSeaResolve"));

static TAutoConsoleVariable<int32> CVarSea(TEXT("sm.Sea"), 1, TEXT("0: calm water; 1: a sea, when a material reads it; 2: always"));
static TAutoConsoleVariable<float> CVarWind(TEXT("sm.Sea.Wind"), 7.f, TEXT("Wind, m/s (1 to 14)"));
static TAutoConsoleVariable<float> CVarDirection(TEXT("sm.Sea.Direction"), 35.f, TEXT("Where the wind blows to, degrees from Unreal's X (into the scene) towards Y (right)"));
static TAutoConsoleVariable<float> CVarFetch(TEXT("sm.Sea.Fetch"), 4.f, TEXT("Open water upwind, km (0.3 to 30): the longer, the longer the waves"));
static TAutoConsoleVariable<float> CVarChop(TEXT("sm.Sea.Chop"), 1.4f, TEXT("How far the crests are pinched (0 to 1.6)"));
static TAutoConsoleVariable<float> CVarSwell(TEXT("sm.Sea.Swell"), 1.f, TEXT("Height of the swell that goes with the surge, 1 = what the surge's water would make (0 to 3)"));
static TAutoConsoleVariable<float> CVarGust(TEXT("sm.Sea.Gust"), 1.f, TEXT("Strength of the gusts that cross the surface (0 to 1.3)"));
static TAutoConsoleVariable<float> CVarWander(TEXT("sm.Sea.Wander"), 1.f, TEXT("How much the wind wanders over the minutes (0 to 2)"));
static TAutoConsoleVariable<int32> CVarSize(TEXT("sm.Sea.Size"), 128, TEXT("Points a side of each tile, 128 or 256"));
static TAutoConsoleVariable<int32> CVarGrid(TEXT("sm.Sea.Grid"), 288, TEXT("Cells a side of the grid that carries the caustics' light, 128 to 512"));
static TAutoConsoleVariable<float> CVarTime(TEXT("sm.Sea.Time"), -1.f, TEXT("0 or more: hold the sea at this second; below 0: it runs by the world's clock"));
static TAutoConsoleVariable<float> CVarFrom(TEXT("sm.Sea.From"), 0.f, TEXT("Seconds added to the world's clock"));

// as in SMSeaSample.ush
static constexpr int32 Tiles = 3;
static constexpr int32 CausticDepths = 3;
static constexpr float CausticTile = 8.f;		// m
static constexpr int32 CausticSize = 640;

static constexpr float WaterDepth = 2.5f;		// m, over the reef
static constexpr int32 SeamPixels = 96, EdgePixels = 8;
static constexpr int32 DrawnSize = CausticSize + SeamPixels + 2 * EdgePixels;
static constexpr float PixelM = CausticTile / CausticSize;
// the near left corner of the caustics' tile on the reef at this depth: its seam runs in front of the glass and down the middle, where two
// panes side by side have their gap (docs/AQUARIUM.md frames, m)
static const FVector2f CausticCorner(-1.6f, -0.6f);
static constexpr float CausticCornerDepth = 2.3f;

namespace
{
	/** What one frame's passes need. */
	struct FState
	{
		int32 Size = 128;
		int32 Grid = 288;
		bool bOn = false;
		bool bJump = false;			// nothing to do with the last frame
		uint32 Frame = 0;
		uint32 DayTurn = 0;
		float Dt = 0.f;
		float Wind = 0.f, Angle = 0.f, Fetch = 0.f, Chop = 0.f, Gust = 0.f;
		float SwellAmplitude = 0.f;	// m
		FVector4f GustAt = FVector4f(0, 0, 0, 0);
		FVector3f ToSun = FVector3f(0, 0, 1);
		FVector4f Surge0 = FVector4f(1, 0, 0, 0);
		float SwellPhase = 0.f;
		SMWake::FMoment Boat;
	};

	class FSeaShader : public FGlobalShader
	{
	public:
		using FGlobalShader::FGlobalShader;
		static bool ShouldCompilePermutation(const FGlobalShaderPermutationParameters& Parameters)
		{
			return IsD3DPlatform(Parameters.Platform) && IsFeatureLevelSupported(Parameters.Platform, ERHIFeatureLevel::SM6);
		}
	};
}

#define SEA_PASS(Define) \
	static void ModifyCompilationEnvironment(const FGlobalShaderPermutationParameters& Parameters, FShaderCompilerEnvironment& Out) \
	{ \
		Out.SetDefine(TEXT(#Define), 1); \
		Out.CompilerFlags.Add(CFLAG_AllowTypedUAVLoads); \
	}

class FSMSeaSpectrumCS : public FSeaShader
{
	DECLARE_GLOBAL_SHADER(FSMSeaSpectrumCS);
	SHADER_USE_PARAMETER_STRUCT(FSMSeaSpectrumCS, FSeaShader);
	SEA_PASS(SPECTRUM)
	BEGIN_SHADER_PARAMETER_STRUCT(FParameters, )
		SHADER_PARAMETER(uint32, MapSize)
		SHADER_PARAMETER(float, DepthM)
		SHADER_PARAMETER(float, WindSpeed)
		SHADER_PARAMETER(float, WindAngle)
		SHADER_PARAMETER(float, Alpha)
		SHADER_PARAMETER(float, Peak)
		SHADER_PARAMETER(float, Spread)
		SHADER_PARAMETER(float, Elongation)
		SHADER_PARAMETER(float, Detail)
		SHADER_PARAMETER(uint32, FirstTile)
		SHADER_PARAMETER_RDG_TEXTURE_UAV(RWTexture2DArray<float4>, OutSpectrum)
	END_SHADER_PARAMETER_STRUCT()
};
IMPLEMENT_GLOBAL_SHADER(FSMSeaSpectrumCS, "/Plugin/SMAquarium/Private/SMSea.usf", "SpectrumCS", SF_Compute);

class FSMSeaModulateCS : public FSeaShader
{
	DECLARE_GLOBAL_SHADER(FSMSeaModulateCS);
	SHADER_USE_PARAMETER_STRUCT(FSMSeaModulateCS, FSeaShader);
	SEA_PASS(MODULATE)
	BEGIN_SHADER_PARAMETER_STRUCT(FParameters, )
		SHADER_PARAMETER(uint32, MapSize)
		SHADER_PARAMETER(float, DepthM)
		SHADER_PARAMETER(uint32, DayTurn)
		SHADER_PARAMETER_RDG_TEXTURE(Texture2DArray<float4>, Spectrum)
		SHADER_PARAMETER_RDG_BUFFER_UAV(RWStructuredBuffer<float4>, Field)
	END_SHADER_PARAMETER_STRUCT()
};
IMPLEMENT_GLOBAL_SHADER(FSMSeaModulateCS, "/Plugin/SMAquarium/Private/SMSea.usf", "ModulateCS", SF_Compute);

class FSMSeaFftCS : public FSeaShader
{
	DECLARE_GLOBAL_SHADER(FSMSeaFftCS);
	SHADER_USE_PARAMETER_STRUCT(FSMSeaFftCS, FSeaShader);
	SEA_PASS(FFT)
	class FSize : SHADER_PERMUTATION_SPARSE_INT("SEA_SIZE", 128, 256);
	using FPermutationDomain = TShaderPermutationDomain<FSize>;
	BEGIN_SHADER_PARAMETER_STRUCT(FParameters, )
		SHADER_PARAMETER(uint32, MapSize)
		SHADER_PARAMETER(uint32, AlongY)
		SHADER_PARAMETER_RDG_BUFFER_UAV(RWStructuredBuffer<float4>, Field)
	END_SHADER_PARAMETER_STRUCT()
};
IMPLEMENT_GLOBAL_SHADER(FSMSeaFftCS, "/Plugin/SMAquarium/Private/SMSea.usf", "FftCS", SF_Compute);

class FSMSeaUnpackCS : public FSeaShader
{
	DECLARE_GLOBAL_SHADER(FSMSeaUnpackCS);
	SHADER_USE_PARAMETER_STRUCT(FSMSeaUnpackCS, FSeaShader);
	SEA_PASS(UNPACK)
	BEGIN_SHADER_PARAMETER_STRUCT(FParameters, )
		SHADER_PARAMETER(uint32, MapSize)
		SHADER_PARAMETER(float, Chop)
		SHADER_PARAMETER(float, GustStrength)
		SHADER_PARAMETER(float, SwellAmplitude)
		SHADER_PARAMETER(float, Rough)
		SHADER_PARAMETER(float, FoamKeep)
		SHADER_PARAMETER(FVector4f, GustAt)
		SHADER_PARAMETER_RDG_BUFFER_UAV(RWStructuredBuffer<float4>, Field)
		SHADER_PARAMETER_RDG_TEXTURE_UAV(RWTexture2DArray<float4>, OutMove)
		SHADER_PARAMETER_RDG_TEXTURE_UAV(RWTexture2DArray<float4>, OutSlope)
	END_SHADER_PARAMETER_STRUCT()
};
IMPLEMENT_GLOBAL_SHADER(FSMSeaUnpackCS, "/Plugin/SMAquarium/Private/SMSea.usf", "UnpackCS", SF_Compute);

class FSMSeaMipCS : public FSeaShader
{
	DECLARE_GLOBAL_SHADER(FSMSeaMipCS);
	SHADER_USE_PARAMETER_STRUCT(FSMSeaMipCS, FSeaShader);
	SEA_PASS(MIP)
	BEGIN_SHADER_PARAMETER_STRUCT(FParameters, )
		SHADER_PARAMETER_RDG_TEXTURE_SRV(Texture2DArray<float4>, Finer)
		SHADER_PARAMETER_SAMPLER(SamplerState, FinerSampler)
		SHADER_PARAMETER_RDG_TEXTURE_UAV(RWTexture2DArray<float4>, Coarser)
		SHADER_PARAMETER(float, InvSize)
	END_SHADER_PARAMETER_STRUCT()
};
IMPLEMENT_GLOBAL_SHADER(FSMSeaMipCS, "/Plugin/SMAquarium/Private/SMSea.usf", "MipCS", SF_Compute);

BEGIN_SHADER_PARAMETER_STRUCT(FSMSeaGrid, )
	SHADER_PARAMETER(FVector2f, Corner)
	SHADER_PARAMETER(float, DrawnM)
	SHADER_PARAMETER(uint32, GridSize)
	SHADER_PARAMETER(float, GridMargin)
END_SHADER_PARAMETER_STRUCT()

class FSMSeaBendCS : public FSeaShader
{
	DECLARE_GLOBAL_SHADER(FSMSeaBendCS);
	SHADER_USE_PARAMETER_STRUCT(FSMSeaBendCS, FSeaShader);
	SEA_PASS(BEND)
	BEGIN_SHADER_PARAMETER_STRUCT(FParameters, )
		SHADER_PARAMETER_STRUCT_INCLUDE(FSMSeaGrid, Grid)
		SHADER_PARAMETER_RDG_TEXTURE(Texture2DArray, Move)
		SHADER_PARAMETER_RDG_TEXTURE(Texture2DArray, Slope)
		SHADER_PARAMETER_SAMPLER(SamplerState, MapSampler)
		SHADER_PARAMETER(FVector3f, ToSun)
		SHADER_PARAMETER(FVector4f, Surge0)
		SHADER_PARAMETER(float, SwellPhase)
		SHADER_PARAMETER_RDG_TEXTURE_UAV(RWTexture2D<float4>, OutBent)
		SHADER_PARAMETER_RDG_TEXTURE_UAV(RWTexture2D<float2>, OutCame)
	END_SHADER_PARAMETER_STRUCT()
};
IMPLEMENT_GLOBAL_SHADER(FSMSeaBendCS, "/Plugin/SMAquarium/Private/SMSeaCaustic.usf", "BendCS", SF_Compute);

BEGIN_SHADER_PARAMETER_STRUCT(FSMSeaDraw, )
	SHADER_PARAMETER_STRUCT_INCLUDE(FSMSeaGrid, Grid)
	SHADER_PARAMETER_RDG_TEXTURE(Texture2D<float4>, Bent)
	SHADER_PARAMETER_RDG_TEXTURE(Texture2D<float2>, Came)
	SHADER_PARAMETER(float, DepthM)
	SHADER_PARAMETER(float, Colours)
	SHADER_PARAMETER(float, PixelM)
	RENDER_TARGET_BINDING_SLOTS()
END_SHADER_PARAMETER_STRUCT()

class FSMSeaDrawVS : public FSeaShader
{
	DECLARE_GLOBAL_SHADER(FSMSeaDrawVS);
	SHADER_USE_PARAMETER_STRUCT(FSMSeaDrawVS, FSeaShader);
	SEA_PASS(DRAW)
	using FParameters = FSMSeaDraw;
};
IMPLEMENT_GLOBAL_SHADER(FSMSeaDrawVS, "/Plugin/SMAquarium/Private/SMSeaCaustic.usf", "DrawVS", SF_Vertex);

class FSMSeaDrawPS : public FSeaShader
{
	DECLARE_GLOBAL_SHADER(FSMSeaDrawPS);
	SHADER_USE_PARAMETER_STRUCT(FSMSeaDrawPS, FSeaShader);
	SEA_PASS(DRAW)
	using FParameters = FSMSeaDraw;
};
IMPLEMENT_GLOBAL_SHADER(FSMSeaDrawPS, "/Plugin/SMAquarium/Private/SMSeaCaustic.usf", "DrawPS", SF_Pixel);

class FSMSeaResolveCS : public FSeaShader
{
	DECLARE_GLOBAL_SHADER(FSMSeaResolveCS);
	SHADER_USE_PARAMETER_STRUCT(FSMSeaResolveCS, FSeaShader);
	SEA_PASS(RESOLVE)
	BEGIN_SHADER_PARAMETER_STRUCT(FParameters, )
		SHADER_PARAMETER_STRUCT_INCLUDE(FSMSeaGrid, Grid)
		SHADER_PARAMETER_RDG_TEXTURE(Texture2DArray, Drawn)
		SHADER_PARAMETER_SAMPLER(SamplerState, DrawnSampler)
		SHADER_PARAMETER(float, PixelM)
		SHADER_PARAMETER(float, SeamM)
		SHADER_PARAMETER_RDG_TEXTURE_UAV(RWTexture2DArray<float4>, OutCaustic)
	END_SHADER_PARAMETER_STRUCT()
};
IMPLEMENT_GLOBAL_SHADER(FSMSeaResolveCS, "/Plugin/SMAquarium/Private/SMSeaCaustic.usf", "ResolveCS", SF_Compute);

// ---------------------------------------------------------------- the render thread's side

namespace
{
	class FMaps : public FRenderResource
	{
	public:
		TRefCountPtr<IPooledRenderTarget> Map[int32(ESMSeaMap::Count)];
		TRefCountPtr<IPooledRenderTarget> Spectrum;
		int32 Users = 0;
		bool bCalm = false;		// what they hold now

		virtual void ReleaseRHI() override
		{
			for (TRefCountPtr<IPooledRenderTarget>& Each : Map)
			{
				Each.SafeRelease();
			}
			Spectrum.SafeRelease();
		}
	};
	TGlobalResource<FMaps> Maps;
	std::atomic<int32> SizeNow = 128;
	const TCHAR* const MapNames[] = {TEXT("SM.Sea.Move"), TEXT("SM.Sea.MoveBefore"), TEXT("SM.Sea.Slope"), TEXT("SM.Sea.Caustic"),
		TEXT("SM.Wake"), TEXT("SM.WakeBefore"), TEXT("SM.Wash")};
}

FIntVector SMSea::GetSize(ESMSeaMap Map)
{
	switch (Map)
	{
	case ESMSeaMap::Wake:
	case ESMSeaMap::WakeBefore:
		return FIntVector(SMWake::Size, 3, FMath::FloorLog2(SMWake::Size) + 1);
	case ESMSeaMap::Wash:
		return FIntVector(SMWake::WashWidth, 1, 5);
	default:
		break;
	}
	return Map == ESMSeaMap::Caustic ? FIntVector(CausticSize, CausticDepths, 7) : FIntVector(SizeNow, Tiles, FMath::FloorLog2(SizeNow) + 1);
}

int32 SMSea::GetHeight(ESMSeaMap Map)
{
	return Map == ESMSeaMap::Wash ? SMWake::WashHeight : GetSize(Map).X;
}

FRHITexture* SMSea::GetMap(ESMSeaMap Map)
{
	return Maps.Map[int32(Map)]->GetRHI();
}

void SMSea::CountUsers(int32 Change)
{
	Maps.Users += Change;
}

/** Flat water under a clear sun. */
static void AddCalm(FRDGBuilder& Graph)
{
	for (int32 M = 0; M < int32(ESMSeaMap::Count); ++M)
	{
		const FRDGTextureRef Texture = Graph.RegisterExternalTexture(Maps.Map[M]);
		for (int32 Mip = 0; Mip < Texture->Desc.NumMips; ++Mip)
		{
			for (int32 Slice = 0; Slice < Texture->Desc.ArraySize; ++Slice)
			{
				const FLinearColor Move(0.f, 0.f, 0.f, Slice < 2 ? 1.f : 0.f), Slope(0.f, 0.f, 1.f, 0.f);
				FRDGTextureUAVDesc Desc(Texture, uint8(Mip));
				Desc.FirstArraySlice = uint16(Slice);
				Desc.NumArraySlices = 1;
				AddClearUAVPass(Graph, Graph.CreateUAV(Desc), M == int32(ESMSeaMap::Caustic) ? FLinearColor::White
					: M > int32(ESMSeaMap::Caustic) ? FLinearColor(0.f, 0.f, 0.f, 0.f) : M == int32(ESMSeaMap::Slope) ? Slope : Move);
			}
		}
	}
	Maps.bCalm = true;
}

void SMSea::MakeMaps()
{
	ENQUEUE_RENDER_COMMAND(SMSeaMakeMaps)([](FRHICommandListImmediate& RHICmdList)
	{
		const int32 Size = SizeNow;
		if (Maps.Map[0].IsValid() && Maps.Map[0]->GetDesc().Extent.X == Size)
		{
			return;
		}
		for (int32 M = 0; M < int32(ESMSeaMap::Count); ++M)
		{
			const FIntVector Shape = GetSize(ESMSeaMap(M));
			Maps.Map[M] = CreateRenderTarget(RHICmdList.CreateTexture(FRHITextureCreateDesc::Create2DArray(MapNames[M], Shape.X, GetHeight(ESMSeaMap(M)), uint16(Shape.Y), PF_FloatRGBA)
				.SetNumMips(uint8(Shape.Z)).SetFlags(ETextureCreateFlags::ShaderResource | ETextureCreateFlags::UAV).SetInitialState(ERHIAccess::SRVMask)), MapNames[M]);
		}
		Maps.Spectrum.SafeRelease();
		FRDGBuilder Graph(RHICmdList, RDG_EVENT_NAME("SM.Sea calm"));
		AddCalm(Graph);
		Graph.Execute();
	});
}

/** Of maps of one size, level by level together, so that they wait for each other only once a level. */
static void AddMips(FRDGBuilder& Graph, FGlobalShaderMap* Shaders, std::initializer_list<FRDGTextureRef> Textures)
{
	for (int32 Mip = 1; Mip < (*Textures.begin())->Desc.NumMips; ++Mip)
	for (const FRDGTextureRef Texture : Textures)
	{
		const int32 Size = Texture->Desc.Extent.X >> Mip;
		auto* Pass = Graph.AllocParameters<FSMSeaMipCS::FParameters>();
		Pass->Finer = Graph.CreateSRV(FRDGTextureSRVDesc::CreateForMipLevel(Texture, Mip - 1));
		Pass->FinerSampler = TStaticSamplerState<SF_Bilinear, AM_Wrap, AM_Wrap, AM_Wrap>::GetRHI();
		Pass->Coarser = Graph.CreateUAV(FRDGTextureUAVDesc(Texture, uint8(Mip)));
		Pass->InvSize = 1.f / float(Size);
		FComputeShaderUtils::AddPass(Graph, RDG_EVENT_NAME("Mip %d", Mip), TShaderMapRef<FSMSeaMipCS>(Shaders), Pass,
			FIntVector(FMath::DivideAndRoundUp(Size, 8), FMath::DivideAndRoundUp(Size, 8), Texture->Desc.ArraySize));
	}
}

/** How much energy the wind gives its waves, beyond what the spectrum says: next to none in a calm, and at sea's own rate above 7 m/s, where it is 1.
 *  After the slopes that Cox and Munk measured from the sun's glitter: https://doi.org/10.1364/JOSA.44.000838 */
static float Roused(float Wind)
{
	const auto Slope2 = [](float U) { return 0.003f + 0.00512f * U; };
	return Slope2(Wind) / Slope2(7.f) / FMath::Pow(Wind / 7.f, 0.44f) * FMath::SmoothStep(0.f, 3.f, Wind);
}

static void AddWaves(FRDGBuilder& Graph, FGlobalShaderMap* Shaders, const FState& S, FRDGTextureRef Move, FRDGTextureRef Slope)
{
	RDG_EVENT_SCOPE_STAT(Graph, SMSeaWaves, "Waves");

	const uint32 N = uint32(S.Size);
	const int32 Groups = S.Size / 8;
	const bool bFresh = !Maps.Spectrum.IsValid();
	if (bFresh)
	{
		Maps.Spectrum = CreateRenderTarget(Graph.RHICmdList.CreateTexture(FRHITextureCreateDesc::Create2DArray(TEXT("SM.Sea.Spectrum"), S.Size, S.Size, Tiles, PF_A32B32G32R32F)
			.SetFlags(ETextureCreateFlags::ShaderResource | ETextureCreateFlags::UAV).SetInitialState(ERHIAccess::SRVMask)), TEXT("SM.Sea.Spectrum"));
	}
	const FRDGTextureRef Spectrum = Graph.RegisterExternalTexture(Maps.Spectrum);
	{
		// the wind changes over minutes: one tile a frame keeps up with it
		const bool bAll = bFresh || S.bJump;
		auto* Pass = Graph.AllocParameters<FSMSeaSpectrumCS::FParameters>();
		Pass->MapSize = N;
		Pass->DepthM = WaterDepth;
		Pass->WindSpeed = S.Wind;
		Pass->WindAngle = S.Angle;
		// Source: https://wikiwaves.org/Ocean-Wave_Spectra#JONSWAP_Spectrum
		constexpr float G = 9.81f;
		Pass->Alpha = 0.076f * FMath::Pow(S.Wind * S.Wind / (S.Fetch * G), 0.22f) * Roused(S.Wind);
		Pass->Peak = 22.f * FMath::Pow(G * G / (S.Wind * S.Fetch), 1.f / 3.f);
		Pass->Spread = 0.2f;
		Pass->Elongation = 0.45f;
		Pass->Detail = 0.012f;
		Pass->FirstTile = bAll ? 0 : S.Frame % Tiles;
		Pass->OutSpectrum = Graph.CreateUAV(Spectrum);
		FComputeShaderUtils::AddPass(Graph, RDG_EVENT_NAME("Spectrum"), TShaderMapRef<FSMSeaSpectrumCS>(Shaders), Pass, FIntVector(Groups, Groups, bAll ? Tiles : 1));
	}
	const FRDGBufferRef Field = Graph.CreateBuffer(FRDGBufferDesc::CreateStructuredDesc(sizeof(FVector4f), N * N * 2 * Tiles), TEXT("SM.Sea.Field"));
	const FRDGBufferUAVRef FieldUAV = Graph.CreateUAV(Field);
	{
		auto* Pass = Graph.AllocParameters<FSMSeaModulateCS::FParameters>();
		Pass->MapSize = N;
		Pass->DepthM = WaterDepth;
		Pass->DayTurn = S.DayTurn;
		Pass->Spectrum = Spectrum;
		Pass->Field = FieldUAV;
		FComputeShaderUtils::AddPass(Graph, RDG_EVENT_NAME("Modulate"), TShaderMapRef<FSMSeaModulateCS>(Shaders), Pass, FIntVector(Groups, Groups, Tiles));
	}
	for (uint32 AlongY = 0; AlongY < 2; ++AlongY)
	{
		auto* Pass = Graph.AllocParameters<FSMSeaFftCS::FParameters>();
		Pass->MapSize = N;
		Pass->AlongY = AlongY;
		Pass->Field = FieldUAV;
		FSMSeaFftCS::FPermutationDomain Which;
		Which.Set<FSMSeaFftCS::FSize>(S.Size);
		FComputeShaderUtils::AddPass(Graph, RDG_EVENT_NAME("FFT %s", AlongY ? TEXT("y") : TEXT("x")), TShaderMapRef<FSMSeaFftCS>(Shaders, Which), Pass, FIntVector(S.Size, 2, Tiles));
	}
	{
		auto* Pass = Graph.AllocParameters<FSMSeaUnpackCS::FParameters>();
		Pass->MapSize = N;
		Pass->Chop = S.Chop;
		Pass->GustStrength = S.Gust;
		Pass->SwellAmplitude = S.SwellAmplitude;
		Pass->Rough = Roused(S.Wind) * FMath::Pow(S.Wind / 7.f, 0.44f);
		Pass->FoamKeep = S.bJump ? 0.f : FMath::Exp(-S.Dt / 0.8f);
		Pass->GustAt = S.GustAt;
		Pass->Field = FieldUAV;
		Pass->OutMove = Graph.CreateUAV(Move);
		Pass->OutSlope = Graph.CreateUAV(Slope);
		FComputeShaderUtils::AddPass(Graph, RDG_EVENT_NAME("Unpack"), TShaderMapRef<FSMSeaUnpackCS>(Shaders), Pass, FIntVector(Groups, Groups, Tiles));
	}
	AddMips(Graph, Shaders, {Move, Slope});
}

static void AddCaustics(FRDGBuilder& Graph, FGlobalShaderMap* Shaders, const FState& S, FRDGTextureRef Move, FRDGTextureRef Slope, FRDGTextureRef Caustic)
{
	RDG_EVENT_SCOPE(Graph, "Caustics");
	FSMSeaGrid Grid;
	// up the sunbeam to the surface, in whole pixels: the seam stays out of sight whatever the sun does, and the pattern does not stir
	const FVector2f Corner = CausticCorner + FVector2f(S.ToSun.X, S.ToSun.Y) * (CausticCornerDepth / S.ToSun.Z);
	Grid.Corner = FVector2f(FMath::RoundToFloat(Corner.X / PixelM) - EdgePixels, FMath::RoundToFloat(Corner.Y / PixelM) - EdgePixels) * PixelM;
	Grid.DrawnM = DrawnSize * PixelM;
	Grid.GridSize = uint32(S.Grid);
	Grid.GridMargin = 0.9f;

	const FIntPoint Points(S.Grid + 1, S.Grid + 1);
	const FRDGTextureRef Bent = Graph.CreateTexture(FRDGTextureDesc::Create2D(Points, PF_A32B32G32R32F, FClearValueBinding::None, TexCreate_UAV | TexCreate_ShaderResource), TEXT("SM.Sea.Bent"));
	const FRDGTextureRef Came = Graph.CreateTexture(FRDGTextureDesc::Create2D(Points, PF_G32R32F, FClearValueBinding::None, TexCreate_UAV | TexCreate_ShaderResource), TEXT("SM.Sea.Came"));
	{
		RDG_EVENT_SCOPE_STAT(Graph, SMSeaBend, "Bend");
		auto* Pass = Graph.AllocParameters<FSMSeaBendCS::FParameters>();
		Pass->Grid = Grid;
		Pass->Move = Move;
		Pass->Slope = Slope;
		Pass->MapSampler = TStaticSamplerState<SF_Trilinear, AM_Wrap, AM_Wrap, AM_Wrap>::GetRHI();
		Pass->ToSun = S.ToSun;
		Pass->Surge0 = S.Surge0;
		Pass->SwellPhase = S.SwellPhase;
		Pass->OutBent = Graph.CreateUAV(Bent);
		Pass->OutCame = Graph.CreateUAV(Came);
		FComputeShaderUtils::AddPass(Graph, RDG_EVENT_NAME("Bend"), TShaderMapRef<FSMSeaBendCS>(Shaders), Pass, FComputeShaderUtils::GetGroupCount(Points, 8));
	}
	const FRDGTextureRef Drawn = Graph.CreateTexture(FRDGTextureDesc::Create2DArray(FIntPoint(DrawnSize, DrawnSize), PF_FloatR11G11B10, FClearValueBinding::Black,
		TexCreate_RenderTargetable | TexCreate_ShaderResource | TexCreate_TargetArraySlicesIndependently, CausticDepths), TEXT("SM.Sea.Drawn"));
	constexpr float Depths[CausticDepths] = {1.2f, 2.f, 3.3f};		// SMSeaSample.ush has the same
	for (int32 D = 0; D < CausticDepths; ++D)
	{
		RDG_EVENT_SCOPE_STAT(Graph, SMSeaDraw, "Draw");
		auto* Pass = Graph.AllocParameters<FSMSeaDraw>();
		Pass->Grid = Grid;
		Pass->Bent = Bent;
		Pass->Came = Came;
		Pass->DepthM = Depths[D];
		Pass->Colours = 0.03f;
		Pass->PixelM = PixelM;
		Pass->RenderTargets[0] = FRenderTargetBinding(Drawn, ERenderTargetLoadAction::EClear, 0, int16(D));
		const TShaderMapRef<FSMSeaDrawVS> Vertex(Shaders);
		const TShaderMapRef<FSMSeaDrawPS> Pixel(Shaders);
		Graph.AddPass(RDG_EVENT_NAME("Draw %.1f m", Depths[D]), Pass, ERDGPassFlags::Raster, [Pass, Vertex, Pixel, Cells = uint32(S.Grid * S.Grid)](FRDGAsyncTask, FRHICommandList& RHICmdList)
		{
			RHICmdList.SetViewport(0.f, 0.f, 0.f, float(DrawnSize), float(DrawnSize), 1.f);
			FGraphicsPipelineStateInitializer Pipeline;
			RHICmdList.ApplyCachedRenderTargets(Pipeline);
			Pipeline.BlendState = TStaticBlendState<CW_RGB, BO_Add, BF_One, BF_One>::GetRHI();
			Pipeline.RasterizerState = TStaticRasterizerState<FM_Solid, CM_None>::GetRHI();
			Pipeline.DepthStencilState = TStaticDepthStencilState<false, CF_Always>::GetRHI();
			Pipeline.BoundShaderState.VertexDeclarationRHI = GEmptyVertexDeclaration.VertexDeclarationRHI;
			Pipeline.BoundShaderState.VertexShaderRHI = Vertex.GetVertexShader();
			Pipeline.BoundShaderState.PixelShaderRHI = Pixel.GetPixelShader();
			Pipeline.PrimitiveType = PT_TriangleList;
			SetGraphicsPipelineState(RHICmdList, Pipeline, 0);
			SetShaderParameters(RHICmdList, Vertex, Vertex.GetVertexShader(), *Pass);
			SetShaderParameters(RHICmdList, Pixel, Pixel.GetPixelShader(), *Pass);
			RHICmdList.DrawPrimitive(0, Cells * 2, 1);
		});
	}
	RDG_EVENT_SCOPE_STAT(Graph, SMSeaResolve, "Resolve");
	{
		auto* Pass = Graph.AllocParameters<FSMSeaResolveCS::FParameters>();
		Pass->Grid = Grid;
		Pass->Drawn = Drawn;
		Pass->DrawnSampler = TStaticSamplerState<SF_Bilinear, AM_Clamp, AM_Clamp, AM_Clamp>::GetRHI();
		Pass->PixelM = PixelM;
		Pass->SeamM = SeamPixels * PixelM;
		Pass->OutCaustic = Graph.CreateUAV(Caustic);
		FComputeShaderUtils::AddPass(Graph, RDG_EVENT_NAME("Resolve"), TShaderMapRef<FSMSeaResolveCS>(Shaders), Pass, FIntVector(CausticSize / 8, CausticSize / 8, CausticDepths));
	}
	AddMips(Graph, Shaders, {Caustic});
}

static void Draw_RenderThread(FRHICommandListImmediate& RHICmdList, const FState& S)
{
	if (!Maps.Map[0].IsValid() || (!S.bOn && Maps.bCalm))
	{
		return;
	}
	FRDGBuilder Graph(RHICmdList, RDG_EVENT_NAME("SM.Sea"));
	{
		RDG_EVENT_SCOPE_STAT(Graph, SMSea, "SMSea");
		if (!S.bOn)
		{
			AddCalm(Graph);
		}
		else
		{
			Maps.bCalm = false;
			FGlobalShaderMap* Shaders = GetGlobalShaderMap(GMaxRHIFeatureLevel);
			FRDGTextureRef Map[int32(ESMSeaMap::Count)];
			for (int32 M = 0; M < int32(ESMSeaMap::Count); ++M)
			{
				Map[M] = Graph.RegisterExternalTexture(Maps.Map[M]);
			}
			const FRDGTextureRef Move = Map[int32(ESMSeaMap::Move)], Before = Map[int32(ESMSeaMap::MoveBefore)], Slope = Map[int32(ESMSeaMap::Slope)];
			FRHICopyTextureInfo Whole;
			Whole.NumMips = uint32(Move->Desc.NumMips);
			Whole.NumSlices = Tiles;
			if (!S.bJump)
			{
				AddCopyTexturePass(Graph, Move, Before, Whole);
			}
			AddWaves(Graph, Shaders, S, Move, Slope);
			if (S.bJump)
			{
				AddCopyTexturePass(Graph, Move, Before, Whole);		// it was always so: nothing moved
			}
			SMWake::Draw(Graph, Shaders, S.Boat, Move, S.Surge0, S.SwellPhase, Map[int32(ESMSeaMap::Wake)], Map[int32(ESMSeaMap::WakeBefore)], Map[int32(ESMSeaMap::Wash)]);
			AddCaustics(Graph, Shaders, S, Move, Slope, Map[int32(ESMSeaMap::Caustic)]);
		}
	}
	Graph.Execute();
}

// ---------------------------------------------------------------- the game thread's side

namespace
{
	/** A smooth wander between -1 and 1 at about one swing in Period seconds: sines that never line up again (service/world/water.py). */
	double Wander(double Time, double Period, double Start)
	{
		constexpr double Rate[] = {1.0, 1.0 / 0.618, 1.0 / 1.759, 1.0 / 0.387}, Share[] = {0.42, 0.26, 0.20, 0.12};
		double Sum = 0.0;
		for (int32 I = 0; I < 4; ++I)
		{
			Sum += Share[I] * FMath::Sin(UE_DOUBLE_TWO_PI * FMath::Fmod(Time * Rate[I] / Period, 1.0) + Start * (I + 1));
		}
		return Sum;
	}

	class FSea
	{
	public:
		FDelegateHandle Ticks;
		FState State;		// what was drawn last
		TWeakObjectPtr<UWorld> World;
		double Time = -1.0;
		float Wind = 0.f, Angle = 0.f, Fetch = 0.f, Chop = 0.f, Gust = 0.f, Swell = 0.f, Wandering = 0.f;
		TStrongObjectPtr<UMaterialParameterCollection> Collection;

		void Tick(UWorld* Playing, ELevelTick, float);
		void Move(double Now);
		void ReadWorld(UWorld* Playing);
	};
	FSea Sea;
}

/** To this second: the wind, the gusts and the waves' phases. */
void FSea::Move(double Now)
{
	const double Dt = Now - Time;
	State.bJump = Time < 0.0 || Dt < 0.0 || Dt > 0.5;
	State.Dt = State.bJump ? 0.f : float(Dt);
	Time = Now;
	// a setting takes a few seconds, so that the sea changes and does not jump
	const float Ease = State.bJump ? 1.f : 1.f - FMath::Exp(-State.Dt / 3.f);
	const auto Follow = [Ease](float& Value, const TAutoConsoleVariable<float>& Var, float Low, float High)
	{
		const float Wanted = Var.GetValueOnGameThread();
		Value += (FMath::Clamp(FMath::IsFinite(Wanted) ? Wanted : Low, Low, High) - Value) * Ease;
	};
	Follow(Wind, CVarWind, 1.f, 14.f);
	Follow(Angle, CVarDirection, -720.f, 720.f);
	Follow(Fetch, CVarFetch, 0.3f, 30.f);
	Follow(Chop, CVarChop, 0.f, 1.6f);
	Follow(Swell, CVarSwell, 0.f, 3.f);
	Follow(Gust, CVarGust, 0.f, 1.3f);
	Follow(Wandering, CVarWander, 0.f, 2.f);

	// the waves' heights follow the wind; their speeds and phases never change
	State.Wind = FMath::Clamp(Wind * float(1.0 + 0.28 * Wandering * Wander(Now, 200.0, 1.3)), 1.f, 16.f);
	State.Angle = FMath::DegreesToRadians(Angle + float(24.0 * Wandering * Wander(Now, 340.0, 2.1)));
	State.Fetch = Fetch * 1000.f;
	State.Chop = Chop;
	State.Gust = Gust;
	State.DayTurn = uint32(uint64(FMath::Fmod(Now, 86400.0) / 86400.0 * 4294967296.0));

	// two layers of gusts, the smaller one quicker, along their own tiles' axes and wrapped there, since they repeat with the tile
	const double Step = State.bJump ? FMath::Fmod(Now, 1000.0) : Dt;
	const auto Travel = [&](int32 X, double Speed, double Tile, double Turned)
	{
		const double Way = State.Angle - Turned;
		State.GustAt[X] = float(FMath::Fmod((State.bJump ? 0.0 : State.GustAt[X]) + Speed * Step * FMath::Cos(Way), Tile));
		State.GustAt[X + 1] = float(FMath::Fmod((State.bJump ? 0.0 : State.GustAt[X + 1]) + Speed * Step * FMath::Sin(Way), Tile));
	};
	Travel(0, 1.6, 23.0, 0.0);
	Travel(2, 2.3, 7.3, 0.6458);
	++State.Frame;
}

/** The sun and the swell, from the collection that every material reads them from. */
void FSea::ReadWorld(UWorld* Playing)
{
	if (!Collection)
	{
		Collection.Reset(LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/Aquarium/MPC_Aquarium"), nullptr, LOAD_NoWarn | LOAD_Quiet));
	}
	FLinearColor Sun(0.f, 0.5f, 0.866f), Surge0(0.35f, 0.94f, 0.f, 0.001366f), Surge1(0.f, 0.f, 0.f, 0.f);
	if (Collection)
	{
		UMaterialParameterCollectionInstance* Mpc = Playing->GetParameterCollectionInstance(Collection.Get());
		Mpc->GetVectorParameterValue(TEXT("Sun"), Sun);
		Mpc->GetVectorParameterValue(TEXT("Surge0"), Surge0);
		Mpc->GetVectorParameterValue(TEXT("Surge1"), Surge1);
	}
	State.ToSun = FVector3f(Sun.R, Sun.G, FMath::Max(Sun.B, 0.1f)).GetSafeNormal();
	State.Surge0 = FVector4f(Surge0);
	State.SwellPhase = Surge1.R;
	// a long wave in shallow water lifts the surface by tanh(k h) of its sideways swing
	State.SwellAmplitude = Swell * Surge0.B / 100.f * FMath::Tanh(Surge0.A * 100.f * WaterDepth);
}

void FSea::Tick(UWorld* Playing, ELevelTick, float)
{
	if (!Playing || (Playing->WorldType != EWorldType::Game && Playing->WorldType != EWorldType::PIE) || !Playing->Scene)
	{
		return;
	}
	USMSubsystem* Aquarium = USMSubsystem::Get();
	if (Aquarium && Aquarium->GetViewsToDraw().IsEmpty())
	{
		return;
	}
	const int32 Wanted = CVarSea.GetValueOnGameThread();
	const int32 Size = CVarSize.GetValueOnGameThread() < 192 ? 128 : 256;
	if (Size != SizeNow)
	{
		SizeNow = Size;
		SMSea::MakeMaps();
		for (TObjectIterator<USMSeaTexture> It; It; ++It)
		{
			It->UpdateResource();
		}
		Time = -1.0;
	}
	if (World != Playing)
	{
		World = Playing;
		Time = -1.0;
	}
	const float Hold = CVarTime.GetValueOnGameThread();
	const double Was = Time;
	Move(Hold >= 0.f ? Hold : (Aquarium ? Aquarium->GetWorldTime() : Playing->GetTimeSeconds()) + FMath::Max(CVarFrom.GetValueOnGameThread(), 0.f));
	ReadWorld(Playing);
	State.Boat = SMWake::Move(Was < 0.0 ? 0.f : float(FMath::Clamp(Time - Was, -1.0, 100.0)), State.bJump);
	State.Size = Size;
	State.Grid = FMath::Clamp(CVarGrid.GetValueOnGameThread(), 128, 512);
	State.bOn = Wanted > 0;
	if (Wanted > 1)
	{
		SMSea::MakeMaps();
	}
	ENQUEUE_RENDER_COMMAND(SMSeaDraw)([S = State, bAlways = Wanted > 1](FRHICommandListImmediate& RHICmdList)
	{
		if (bAlways || Maps.Users > 0)
		{
			Draw_RenderThread(RHICmdList, S);
		}
	});
}

/** sm.Sea.Dump folder [from s] [step s] [frames] [film | last]: the maps at those times as raw half floats, for aquarium/tools/sea_check.py.
 *  "film" writes less of each frame, "last" only the last one. The swell runs at 7.2 s, there being no service. */
static void Dump(const TArray<FString>& Args, UWorld* Playing)
{
	if (Args.IsEmpty() || !Playing)
	{
		return;
	}
	const auto Number = [&Args](int32 I, double Else) { return Args.IsValidIndex(I) ? FCString::Atod(*Args[I]) : Else; };
	const double From = Number(1, 60.0), Step = Number(2, 1.0 / 60.0);
	const int32 Frames = FMath::Clamp(int32(Number(3, 1.0)), 1, 2000);
	const bool bFilm = Args.Contains(TEXT("film")), bLast = Args.Contains(TEXT("last"));
	SMSea::MakeMaps();
	for (int32 F = 0; F < Frames; ++F)
	{
		Sea.Move(From + F * Step);
		Sea.ReadWorld(Playing);
		FState S = Sea.State;
		S.Size = SizeNow;
		S.Grid = FMath::Clamp(CVarGrid.GetValueOnGameThread(), 128, 512);
		S.bOn = true;
		S.SwellPhase = float(FMath::Fmod((From + F * Step) / 7.2, 1.0) * UE_DOUBLE_TWO_PI);
		S.Boat = SMWake::Move(float(Step), F == 0);			// the one of sm.Wake.Boat
		ENQUEUE_RENDER_COMMAND(SMSeaDump)([S, F, bFilm, bFiles = !bLast || F + 1 == Frames, bBoat = S.Boat.bOn && F + 1 == Frames, Folder = Args[0]](FRHICommandListImmediate& RHICmdList)
		{
			Draw_RenderThread(RHICmdList, S);
			const TCHAR* const Names[] = {TEXT("move"), TEXT("before"), TEXT("slope"), TEXT("caustic")};
			const int32 Mip = bFilm ? 1 : 0;
			for (int32 M = 0; bFiles && M <= int32(ESMSeaMap::Caustic); ++M)
			{
				const FIntVector Shape = SMSea::GetSize(ESMSeaMap(M));
				TArray<FFloat16Color> All, Slice;
				for (int32 D = 0; D < Shape.Y && (!bFilm || !(M & 1) || (M == 3 && D == 0)); ++D)
				{
					FReadSurfaceDataFlags Flags(RCM_MinMax);
					Flags.SetArrayIndex(bFilm && M == 3 ? 1 : D);
					Flags.SetMip(Mip);
					RHICmdList.ReadSurfaceFloatData(SMSea::GetMap(ESMSeaMap(M)), FIntRect(0, 0, Shape.X >> Mip, Shape.X >> Mip), Slice, Flags);
					All.Append(Slice);
				}
				if (!All.IsEmpty())
				{
					FFileHelper::SaveArrayToFile(TConstArrayView64<uint8>(reinterpret_cast<const uint8*>(All.GetData()), All.NumBytes()),
						*FString::Printf(TEXT("%s/%s_%04d.bin"), *Folder, Names[M], F));
				}
			}
			for (int32 M = int32(ESMSeaMap::Wake); bBoat && M < int32(ESMSeaMap::Count); ++M)
			{
				const FIntVector Shape = SMSea::GetSize(ESMSeaMap(M));
				TArray<FFloat16Color> All, Slice;
				for (int32 D = 0; D < Shape.Y; ++D)
				{
					FReadSurfaceDataFlags Flags(RCM_MinMax);
					Flags.SetArrayIndex(D);
					RHICmdList.ReadSurfaceFloatData(SMSea::GetMap(ESMSeaMap(M)), FIntRect(0, 0, Shape.X, SMSea::GetHeight(ESMSeaMap(M))), Slice, Flags);
					All.Append(Slice);
				}
				FFileHelper::SaveArrayToFile(TConstArrayView64<uint8>(reinterpret_cast<const uint8*>(All.GetData()), All.NumBytes()),
					*FString::Printf(TEXT("%s/%s.bin"), *Folder, M == int32(ESMSeaMap::Wake) ? TEXT("wake") : M == int32(ESMSeaMap::Wash) ? TEXT("wash") : TEXT("wake_before")));
			}
		});
		FlushRenderingCommands();
	}
	UE_LOG(LogSMAquarium, Display, TEXT("sea: %d frame(s) from %.1f s in %s; wind %.2f m/s to %.0f degrees, chop %.2f"), Frames, From, *Args[0],
		Sea.State.Wind, FMath::RadiansToDegrees(Sea.State.Angle), Sea.State.Chop);
	Sea.Time = -1.0;
}
static FAutoConsoleCommandWithWorldAndArgs DumpCommand(TEXT("sm.Sea.Dump"), TEXT("folder [from s] [step s] [frames] [film | last]: write the sea's maps to files"),
	FConsoleCommandWithWorldAndArgsDelegate::CreateStatic(&Dump));

void SMSea::Start()
{
	Sea.Ticks = FWorldDelegates::OnWorldTickEnd.AddRaw(&Sea, &FSea::Tick);
}

void SMSea::Stop()
{
	FWorldDelegates::OnWorldTickEnd.Remove(Sea.Ticks);
	Sea.Collection.Reset();
}
