#include "SMConvert.h"

#include "DataDrivenShaderPlatformInfo.h"
#include "GlobalShader.h"
#include "RenderGraphBuilder.h"
#include "RenderGraphUtils.h"
#include "ShaderParameterStruct.h"

class FSMRgbToNv12CS : public FGlobalShader
{
	DECLARE_GLOBAL_SHADER(FSMRgbToNv12CS);
	SHADER_USE_PARAMETER_STRUCT(FSMRgbToNv12CS, FGlobalShader);

	BEGIN_SHADER_PARAMETER_STRUCT(FParameters, )
		SHADER_PARAMETER_RDG_TEXTURE(Texture2D<float4>, Picture)
		SHADER_PARAMETER_RDG_TEXTURE_UAV(RWTexture2D<float>, OutLuma)
		SHADER_PARAMETER_RDG_TEXTURE_UAV(RWTexture2D<float2>, OutChroma)
		SHADER_PARAMETER(FIntPoint, PictureSize)
		SHADER_PARAMETER(FIntPoint, PictureAt)
		SHADER_PARAMETER(uint32, Frame)
	END_SHADER_PARAMETER_STRUCT()

	static bool ShouldCompilePermutation(const FGlobalShaderPermutationParameters& Parameters)
	{
		return IsD3DPlatform(Parameters.Platform) && IsFeatureLevelSupported(Parameters.Platform, ERHIFeatureLevel::SM6);
	}
};

IMPLEMENT_GLOBAL_SHADER(FSMRgbToNv12CS, "/Plugin/SMAquarium/Private/SMRgbToNv12.usf", "MainCS", SF_Compute);

void SMAddNv12Pass(FRDGBuilder& Graph, FRDGTextureRef Picture, FIntPoint At, FIntPoint Size, uint32 Frame, FRDGTextureRef& OutLuma, FRDGTextureRef& OutChroma)
{
	const FIntPoint Half = Size / 2;
	OutLuma = Graph.CreateTexture(FRDGTextureDesc::Create2D(Size, PF_R8, FClearValueBinding::None, TexCreate_UAV), TEXT("SM.Luma"));
	OutChroma = Graph.CreateTexture(FRDGTextureDesc::Create2D(Half, PF_R8G8, FClearValueBinding::None, TexCreate_UAV), TEXT("SM.Chroma"));
	auto* Pass = Graph.AllocParameters<FSMRgbToNv12CS::FParameters>();
	Pass->Picture = Picture;
	Pass->OutLuma = Graph.CreateUAV(OutLuma);
	Pass->OutChroma = Graph.CreateUAV(OutChroma);
	Pass->PictureSize = Size;
	Pass->PictureAt = At;
	Pass->Frame = Frame;
	FComputeShaderUtils::AddPass(Graph, RDG_EVENT_NAME("SM.RgbToNv12 %dx%d", Size.X, Size.Y),
		TShaderMapRef<FSMRgbToNv12CS>(GetGlobalShaderMap(GMaxRHIFeatureLevel)), Pass, FComputeShaderUtils::GetGroupCount(Half, 8));
}

class FSMRgbToP010CS : public FGlobalShader
{
	DECLARE_GLOBAL_SHADER(FSMRgbToP010CS);
	SHADER_USE_PARAMETER_STRUCT(FSMRgbToP010CS, FGlobalShader);

	class FScaled : SHADER_PERMUTATION_BOOL("SCALED");
	using FPermutationDomain = TShaderPermutationDomain<FScaled>;

	BEGIN_SHADER_PARAMETER_STRUCT(FParameters, )
		SHADER_PARAMETER_RDG_TEXTURE(Texture2D<float4>, Picture)
		SHADER_PARAMETER_RDG_TEXTURE_UAV(RWTexture2D<float>, OutLuma)
		SHADER_PARAMETER_RDG_TEXTURE_UAV(RWTexture2D<float2>, OutChroma)
		SHADER_PARAMETER(FIntPoint, PictureSize)
		SHADER_PARAMETER(FIntPoint, PictureAt)
		SHADER_PARAMETER(FIntPoint, SentSize)
		SHADER_PARAMETER(uint32, Frame)
	END_SHADER_PARAMETER_STRUCT()

	static bool ShouldCompilePermutation(const FGlobalShaderPermutationParameters& Parameters)
	{
		return IsD3DPlatform(Parameters.Platform) && IsFeatureLevelSupported(Parameters.Platform, ERHIFeatureLevel::SM6);
	}
};

IMPLEMENT_GLOBAL_SHADER(FSMRgbToP010CS, "/Plugin/SMAquarium/Private/SMRgbToP010.usf", "MainCS", SF_Compute);

void SMAddP010Pass(FRDGBuilder& Graph, FRDGTextureRef Picture, FIntPoint At, FIntPoint Size, FIntPoint Sent, uint32 Frame, FRDGTextureRef& OutLuma, FRDGTextureRef& OutChroma)
{
	const FIntPoint Half = Sent / 2;
	OutLuma = Graph.CreateTexture(FRDGTextureDesc::Create2D(Sent, PF_G16, FClearValueBinding::None, TexCreate_UAV), TEXT("SM.Luma"));
	OutChroma = Graph.CreateTexture(FRDGTextureDesc::Create2D(Half, PF_G16R16, FClearValueBinding::None, TexCreate_UAV), TEXT("SM.Chroma"));
	auto* Pass = Graph.AllocParameters<FSMRgbToP010CS::FParameters>();
	Pass->Picture = Picture;
	Pass->OutLuma = Graph.CreateUAV(OutLuma);
	Pass->OutChroma = Graph.CreateUAV(OutChroma);
	Pass->PictureSize = Size;
	Pass->PictureAt = At;
	Pass->SentSize = Sent;
	Pass->Frame = Frame;
	FSMRgbToP010CS::FPermutationDomain Which;
	Which.Set<FSMRgbToP010CS::FScaled>(Sent != Size);
	FComputeShaderUtils::AddPass(Graph, RDG_EVENT_NAME("SM.RgbToP010 %dx%d to %dx%d", Size.X, Size.Y, Sent.X, Sent.Y),
		TShaderMapRef<FSMRgbToP010CS>(GetGlobalShaderMap(GMaxRHIFeatureLevel), Which), Pass, FComputeShaderUtils::GetGroupCount(Half, 8));
}

class FSMPanelCS : public FGlobalShader
{
	DECLARE_GLOBAL_SHADER(FSMPanelCS);
	SHADER_USE_PARAMETER_STRUCT(FSMPanelCS, FGlobalShader);

	BEGIN_SHADER_PARAMETER_STRUCT(FParameters, )
		SHADER_PARAMETER_RDG_BUFFER_SRV(StructuredBuffer<uint>, Cells)
		SHADER_PARAMETER_RDG_TEXTURE_UAV(RWTexture2D<float>, OutLuma)
		SHADER_PARAMETER_RDG_TEXTURE_UAV(RWTexture2D<float2>, OutChroma)
		SHADER_PARAMETER(FIntPoint, PanelAt)
		SHADER_PARAMETER(FIntPoint, PanelSize)
	END_SHADER_PARAMETER_STRUCT()

	static bool ShouldCompilePermutation(const FGlobalShaderPermutationParameters& Parameters)
	{
		return IsD3DPlatform(Parameters.Platform) && IsFeatureLevelSupported(Parameters.Platform, ERHIFeatureLevel::SM6);
	}
};

IMPLEMENT_GLOBAL_SHADER(FSMPanelCS, "/Plugin/SMAquarium/Private/SMPanel.usf", "MainCS", SF_Compute);

void SMAddPanelPass(FRDGBuilder& Graph, const FSMPanel& Panel, FRDGTextureRef Luma, FRDGTextureRef Chroma)
{
	auto* Pass = Graph.AllocParameters<FSMPanelCS::FParameters>();
	Pass->Cells = Graph.CreateSRV(CreateStructuredBuffer(Graph, TEXT("SM.Panel"), Panel.Cells));
	Pass->OutLuma = Graph.CreateUAV(Luma);
	Pass->OutChroma = Graph.CreateUAV(Chroma);
	Pass->PanelAt = Panel.At;
	Pass->PanelSize = Panel.Size;
	FComputeShaderUtils::AddPass(Graph, RDG_EVENT_NAME("SM.Panel %dx%d", Panel.Size.X, Panel.Size.Y),
		TShaderMapRef<FSMPanelCS>(GetGlobalShaderMap(GMaxRHIFeatureLevel)), Pass, FComputeShaderUtils::GetGroupCount(Panel.Size / 2, 8));
}
