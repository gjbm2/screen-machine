#include "SMHdr.h"

#include "DataDrivenShaderPlatformInfo.h"
#include "GlobalShader.h"
#include "PostProcess/PostProcessMaterialInputs.h"
#include "RenderGraphBuilder.h"
#include "RenderGraphUtils.h"
#include "ScreenPass.h"
#include "ShaderParameterStruct.h"
#include "SMProtocol.h"

class FSMHdrPS : public FGlobalShader
{
	DECLARE_GLOBAL_SHADER(FSMHdrPS);
	SHADER_USE_PARAMETER_STRUCT(FSMHdrPS, FGlobalShader);

	BEGIN_SHADER_PARAMETER_STRUCT(FParameters, )
		SHADER_PARAMETER_RDG_TEXTURE(Texture2D<float4>, Picture)
		SHADER_PARAMETER_RDG_BUFFER_SRV(StructuredBuffer<float>, Curve)
		SHADER_PARAMETER(FIntPoint, InputAt)
		SHADER_PARAMETER(FIntPoint, OutputAt)
		SHADER_PARAMETER(float, FilmSlope)
		SHADER_PARAMETER(float, FilmToe)
		SHADER_PARAMETER(float, FilmShoulder)
		SHADER_PARAMETER(float, FilmBlackClip)
		SHADER_PARAMETER(float, FilmWhiteClip)
		SHADER_PARAMETER(float, ToneCurve)
		SHADER_PARAMETER(float, BlueCorrection)
		SHADER_PARAMETER(float, White)
		SHADER_PARAMETER(float, Peak)
		SHADER_PARAMETER(float, Gain)
		SHADER_PARAMETER(float, KneeLog)
		SHADER_PARAMETER(float, CurveStep)
		SHADER_PARAMETER(uint32, CurveNum)
		SHADER_PARAMETER(uint32, Frame)
		RENDER_TARGET_BINDING_SLOTS()
	END_SHADER_PARAMETER_STRUCT()

	static bool ShouldCompilePermutation(const FGlobalShaderPermutationParameters& Parameters)
	{
		return IsD3DPlatform(Parameters.Platform) && IsFeatureLevelSupported(Parameters.Platform, ERHIFeatureLevel::SM6);
	}
};

IMPLEMENT_GLOBAL_SHADER(FSMHdrPS, "/Plugin/SMAquarium/Private/SMHdr.usf", "MainPS", SF_Pixel);

/** The engine's film curve on one channel: log10 of the light to display light (SMHdr.usf's Film, which has to stay the same). */
struct FSMFilm
{
	double Slope, Toe, Shoulder, BlackClip, WhiteClip;

	double At(double L) const
	{
		const double Grey = FMath::LogX(10.0, 0.18);
		const double ToeScale = 1.0 + BlackClip - Toe, ShoulderScale = 1.0 + WhiteClip - Shoulder;
		const double B = (0.18 + BlackClip) / ToeScale - 1.0;
		const double ToeAt = Toe > 0.8 ? (1.0 - Toe - 0.18) / Slope + Grey : Grey - 0.5 * FMath::Loge((1.0 + B) / (1.0 - B)) * (ToeScale / Slope);
		const double Straight = (1.0 - Toe) / Slope - ToeAt;
		const double ShoulderAt = Shoulder / Slope - Straight;
		const double Line = Slope * (L + Straight);
		const double Low = L < ToeAt ? -BlackClip + 2.0 * ToeScale / (1.0 + FMath::Exp(-2.0 * Slope / ToeScale * (L - ToeAt))) : Line;
		const double High = L > ShoulderAt ? 1.0 + WhiteClip - 2.0 * ShoulderScale / (1.0 + FMath::Exp(2.0 * Slope / ShoulderScale * (L - ShoulderAt))) : Line;
		double T = FMath::Clamp((L - ToeAt) / (ShoulderAt - ToeAt), 0.0, 1.0);
		T = ShoulderAt < ToeAt ? 1.0 - T : T;
		T = (3.0 - 2.0 * T) * T * T;
		return FMath::Max(0.0, Low + (High - Low) * T);
	}
	bool operator==(const FSMFilm&) const = default;
};

/** The HDR curve from the knee on. Its steepness goes from the film curve's own there to 1 (the scene's own light) within Over decades,
 *  and is taken back as it nears the peak: aquarium/handover/wip/hdr/grade.py, curves(). */
struct FSMOpened
{
	static constexpr int32 Num = 1024;
	static constexpr double Decades = 4.0, Knee = 0.6, Over = 0.45;
	static constexpr int32 Fine = 16;			// steps of the sum between two entries

	FSMFilm Film{};
	double Peak = 0.0;
	double From = 0.0;							// log10 of the light at the knee
	TArray<float> Ln;

	void Make(const FSMFilm& InFilm, double InPeak)
	{
		Film = InFilm;
		Peak = InPeak;
		double Low = -4.0, High = 4.0;
		for (int32 I = 0; I < 60; ++I)
		{
			const double Middle = 0.5 * (Low + High);
			(Film.At(Middle) < Knee ? Low : High) = Middle;
		}
		From = High;
		const double Ln10 = FMath::Loge(10.0), D = 1e-4;
		const double First = (FMath::Loge(Film.At(From)) - FMath::Loge(Film.At(From - D))) / D / Ln10;
		const double Top = FMath::Loge(FMath::Max(Peak, 1.0)), Step = Decades / (Num - 1) / Fine;
		double Y = FMath::Loge(Film.At(From));
		const double Span = Top - Y;
		Ln.SetNumUninitialized(Num);
		Ln[0] = float(Y);
		for (int32 I = 1; I < Num; ++I)
		{
			for (int32 K = 1; K <= Fine; ++K)
			{
				const double U = FMath::Min(((I - 1) * Fine + K) * Step / Over, 1.0);
				const double Steep = First + (1.0 - First) * U * U * (3.0 - 2.0 * U);
				const double Left = FMath::Max((Top - Y) / Span, 0.0);
				Y += Steep * (1.0 - FMath::Pow(1.0 - Left, 2.5)) * Step * Ln10;
			}
			Ln[I] = float(Y);
		}

		// for a scene that ends its light itself (the jellies: no film curve): how much more light than SDR's a picture of 0..1 gets, by the same curve.
		// So what turns an HDR picture back to SDR (stream_service, aquarium_hdr.py) is right for these too.
		for (int32 I = 0; I < Num; ++I)
		{
			const double Shown = double(I) / (Num - 1);
			double More = 1.0;
			if (Shown > Knee)
			{
				double A = From, B = From + Decades;
				for (int32 K = 0; K < 60; ++K)
				{
					const double Middle = 0.5 * (A + B);
					(Film.At(Middle) < Shown ? A : B) = Middle;
				}
				const double At = FMath::Clamp((A - From) / Decades * (Num - 1), 0.0, Num - 1.001);
				const int32 J = int32(At);
				More = FMath::Max(FMath::Exp(FMath::Lerp(double(Ln[J]), double(Ln[J + 1]), At - J)) / Shown, 1.0);
			}
			Ln.Add(float(More));
		}
	}
};

void FSMHdrExtension::SubscribeToPostProcessingPass(EPostProcessingPass Pass, const FSceneView& View, FPostProcessingPassDelegateArray& Callbacks, bool)
{
	if (Pass == EPostProcessingPass::Tonemap)
	{
		Callbacks.Add(FPostProcessingPassDelegate::CreateSP(this, &FSMHdrExtension::Draw));
	}
}

FScreenPassTexture FSMHdrExtension::Draw(FRDGBuilder& Graph, const FSceneView& View, const FPostProcessMaterialInputs& Inputs)
{
	const FScreenPassTexture Scene = FScreenPassTexture::CopyFromSlice(Graph, Inputs.GetInput(EPostProcessMaterialInput::SceneColor));
	const FSMHdrLook* Found = Looks.Find(View.GetViewKey());
	const FSMHdrLook Look = Found ? *Found : FSMHdrLook();
	const FFinalPostProcessSettings& Post = View.FinalPostProcessSettings;
	// a few numbers, worked out once for each look: only the render thread comes here
	static FSMOpened Opened;
	const FSMFilm Film{Post.FilmSlope, Post.FilmToe, Post.FilmShoulder, Post.FilmBlackClip, Post.FilmWhiteClip};
	const double Peak = Look.Peak / Look.White;
	if (Opened.Ln.IsEmpty() || !(Opened.Film == Film) || Opened.Peak != Peak)
	{
		Opened.Make(Film, Peak);
	}

	FScreenPassRenderTarget Output = Inputs.OverrideOutput;
	if (!Output.IsValid())
	{
		// FXAA wants luma in alpha, so not the target's own 10:10:10:2
		const FRDGTextureDesc Desc = FRDGTextureDesc::Create2D(Scene.Texture->Desc.Extent, PF_FloatRGBA, FClearValueBinding::Black, TexCreate_ShaderResource | TexCreate_RenderTargetable);
		Output = FScreenPassRenderTarget(Graph.CreateTexture(Desc, TEXT("SM.Hdr")), Scene.ViewRect, ERenderTargetLoadAction::ENoAction);
	}
	auto* Pass = Graph.AllocParameters<FSMHdrPS::FParameters>();
	Pass->Picture = Scene.Texture;
	Pass->Curve = Graph.CreateSRV(CreateStructuredBuffer(Graph, TEXT("SM.HdrCurve"), Opened.Ln));
	Pass->InputAt = Scene.ViewRect.Min;
	Pass->OutputAt = Output.ViewRect.Min;
	Pass->FilmSlope = Post.FilmSlope;
	Pass->FilmToe = Post.FilmToe;
	Pass->FilmShoulder = Post.FilmShoulder;
	Pass->FilmBlackClip = Post.FilmBlackClip;
	Pass->FilmWhiteClip = Post.FilmWhiteClip;
	Pass->ToneCurve = FMath::Clamp(Post.ToneCurveAmount, 0.f, 1.f);
	Pass->BlueCorrection = FMath::Clamp(Post.BlueCorrection, 0.f, 1.f);
	Pass->White = Look.White;
	Pass->Peak = float(Peak);
	Pass->Gain = Look.Gain;
	Pass->KneeLog = float(Opened.From);
	Pass->CurveStep = float(FSMOpened::Decades / (FSMOpened::Num - 1));
	Pass->CurveNum = FSMOpened::Num;
	Pass->Frame = View.Family->FrameNumber;
	Pass->RenderTargets[0] = Output.GetRenderTargetBinding();
	const TShaderMapRef<FSMHdrPS> Shader(GetGlobalShaderMap(View.GetFeatureLevel()));
	AddDrawScreenPass(Graph, RDG_EVENT_NAME("SM.Hdr %dx%d", Output.ViewRect.Width(), Output.ViewRect.Height()), FScreenPassViewInfo(View),
		FScreenPassTextureViewport(Output), FScreenPassTextureViewport(Scene), Shader, Pass);
	return MoveTemp(Output);
}
