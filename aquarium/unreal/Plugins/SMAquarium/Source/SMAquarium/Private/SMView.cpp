#include "SMView.h"

#include "ContentStreaming.h"
#include "Engine/Engine.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "LegacyScreenPercentageDriver.h"
#include "SceneView.h"
#include "SceneViewExtension.h"
#include "ShowFlags.h"
#include "SMProtocol.h"

bool FSMGlass::Set(const FVector& InEye, const FVector& LowerLeft, const FVector& LowerRight, const FVector& UpperLeft)
{
	const FVector E = SM::ToUnreal(InEye), LL = SM::ToUnreal(LowerLeft), LR = SM::ToUnreal(LowerRight), UL = SM::ToUnreal(UpperLeft);
	const FVector Right = (LR - LL).GetSafeNormal();
	const FVector Up = (UL - LL).GetSafeNormal();
	const FVector In = FVector::CrossProduct(Right, Up);
	const double D = (LL - E) | In;
	const double L = (LL - E) | Right, R = (LR - E) | Right;
	const double B = (LL - E) | Up, T = (UL - E) | Up;
	if (FMath::Abs(Right | Up) > 0.01 || D < 1.0 || R - L < 1.0 || T - B < 1.0)
	{
		return false;
	}
	Eye = E;
	Distance = float(D);
	Fov = float(FMath::RadiansToDegrees(2.0 * FMath::Atan((R - L) / (2.0 * D))));
	const FMatrix Axes = FRotationMatrix::MakeFromXZ(In, Up);
	Facing = Axes.Rotator();
	// Unreal's view space: x right, y up, z into the scene
	Rotation = FInverseRotationMatrix(Facing) * FMatrix(FPlane(0, 0, 1, 0), FPlane(1, 0, 0, 0), FPlane(0, 1, 0, 0), FPlane(0, 0, 0, 1));
	Projection = FMatrix(
		FPlane(2.0 * D / (R - L), 0, 0, 0),
		FPlane(0, 2.0 * D / (T - B), 0, 0),
		FPlane(-(R + L) / (R - L), -(T + B) / (T - B), 0, 1),
		FPlane(0, 0, D, 0));
	return true;
}

UTextureRenderTarget2D* FSMView::MakeTarget(FIntPoint Size)
{
	UTextureRenderTarget2D* New = NewObject<UTextureRenderTarget2D>(GetTransientPackage());
	New->ClearColor = FLinearColor::Black;
	// 10 bits, display-encoded by the tonemapper (a float target would come out linear), or by SMHdr.usf for an HDR view
	New->InitCustomFormat(Size.X, Size.Y, PF_A2B10G10R10, false);
	New->UpdateResourceImmediate(true);
	return New;
}

void FSMView::Make(UWorld* World, const FIPv4Endpoint& Service)
{
	Target.Reset(MakeTarget(FIntPoint(Format.Width, Format.Height)));
	State.Allocate(World->GetFeatureLevel());
	Encoder = FSMEncoder::Create(Service, Format);
}

FSMView::~FSMView()
{
	if (Encoder)
	{
		Encoder->Close();
	}
	State.Destroy();
}

TUniquePtr<FSceneViewFamilyContext> FSMView::MakeFamily(TConstArrayView<FSMView*> Windows, UTextureRenderTarget2D* Into, UWorld* World, bool bFirst,
	const TOptional<float>& ExposureBias)
{
	FTextureRenderTargetResource* Picture = Into->GameThread_GetRenderTargetResource();
	TUniquePtr<FSceneViewFamilyContext> Family = MakeUnique<FSceneViewFamilyContext>(
		FSceneViewFamily::ConstructionValues(Picture, World->Scene, FEngineShowFlags(ESFIM_Game)).SetTime(World->GetTime()).SetRealtimeUpdate(true));
	const bool bHdr = Windows[0]->Format.bHdr;
	Family->SceneCaptureSource = bHdr ? SCS_FinalColorHDR : SCS_FinalColorLDR;
	Family->ViewMode = VMI_Lit;
	Family->bIsMainViewFamily = true;
	Family->bIsFirstViewInMultipleViewFamily = bFirst;
	Family->bAdditionalViewFamily = !bFirst;
	EngineShowFlagOverride(ESFIM_Game, VMI_Lit, Family->EngineShowFlags, false);
	Family->EngineShowFlags.ScreenPercentage = true;
	Family->EngineShowFlags.OnScreenDebug = false;
	Family->ViewExtensions = GEngine->ViewExtensions->GatherActiveExtensions(FSceneViewExtensionContext(World->Scene));
	for (const FSceneViewExtensionRef& Extension : Family->ViewExtensions)
	{
		Extension->SetupViewFamily(*Family);
	}
	if (bHdr)
	{
		const TSharedRef<FSMHdrExtension, ESPMode::ThreadSafe> Hdr = MakeShared<FSMHdrExtension, ESPMode::ThreadSafe>();
		for (FSMView* Window : Windows)
		{
			Hdr->Add(Window->State.GetReference()->GetViewKey(), Window->Hdr);
		}
		Family->ViewExtensions.Add(Hdr);
	}
	int32 X = 0;
	for (FSMView* Window : Windows)
	{
		Window->Drawn.Reset(Into);
		Window->DrawnAt = FIntPoint(X, 0);
		Window->AddTo(*Family, World, ExposureBias);
		X += Window->Format.Width;
	}
	Family->SetScreenPercentageInterface(new FLegacyScreenPercentageDriver(*Family, Windows[0]->Resolution));
	World->LastRenderTime = World->GetTimeSeconds();
	return Family;
}

void FSMView::AddTo(FSceneViewFamilyContext& Family, UWorld* World, const TOptional<float>& ExposureBias)
{
	FSceneViewInitOptions Options;
	Options.ViewFamily = &Family;
	Options.SetViewRectangle(FIntRect(DrawnAt, DrawnAt + FIntPoint(Format.Width, Format.Height)));
	Options.ViewOrigin = Options.ViewLocation = Glass.Eye;
	Options.ViewRotation = Glass.Facing;
	Options.ViewRotationMatrix = Glass.Rotation;
	Options.ProjectionMatrix = Glass.Projection;
	Options.FOV = Options.DesiredFOV = Glass.Fov;
	Options.SceneViewStateInterface = State.GetReference();
	Options.bInCameraCut = bCut;
	FSceneView* View = new FSceneView(Options);
	Family.Views.Add(View);
	View->bCameraCut = bCut;
	View->StartFinalPostprocessSettings(Glass.Eye);
	if (ExposureBias.IsSet())
	{
		View->FinalPostProcessSettings.bOverride_AutoExposureBias = true;
		View->FinalPostProcessSettings.AutoExposureBias = *ExposureBias;
	}
	View->EndFinalPostprocessSettings(Options);
	for (const FSceneViewExtensionRef& Extension : Family.ViewExtensions)
	{
		Extension->SetupView(Family, *View);
	}

	IStreamingManager::Get().AddViewInformation(Glass.Eye, Format.Width, Format.Width * Glass.Projection.M[0][0]);
	World->ViewLocationsRenderedLastFrame.Add(Glass.Eye);
	FWorldCachedViewInfo& Seen = World->CachedViewInfoRenderedLastFrame.AddDefaulted_GetRef();
	Seen.ViewMatrix = View->ViewMatrices.GetWorldToView();
	Seen.ProjectionMatrix = View->ViewMatrices.GetViewToClip();
	Seen.ViewProjectionMatrix = View->ViewMatrices.GetWorldToClip();
	Seen.ViewToWorld = View->ViewMatrices.GetViewToWorld();
}
