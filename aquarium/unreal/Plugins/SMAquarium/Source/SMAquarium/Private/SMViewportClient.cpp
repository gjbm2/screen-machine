#include "SMViewportClient.h"

#include "CanvasTypes.h"
#include "HAL/IConsoleManager.h"
#include "Engine/World.h"
#include "EngineModule.h"
#include "RendererInterface.h"
#include "SceneView.h"
#include "SMSubsystem.h"

static TAutoConsoleVariable<int32> CVarOneFamily(TEXT("sm.OneFamily"), 0,
	TEXT("1: windows drawn in the same frame are one view family, as split screen is, so what does not depend on the eye is done once. 0: a family each."));

void USMViewportClient::Draw(FViewport* InViewport, FCanvas* SceneCanvas)
{
	USMSubsystem* Aquarium = USMSubsystem::Get();
	if (!Aquarium)
	{
		Super::Draw(InViewport, SceneCanvas);
		return;
	}
	UWorld* Reef = Aquarium->GetWorld();
	const TArray<FSMView*> Views = Aquarium->GetViewsToDraw();
	if (Views.IsEmpty() || !Reef->Scene)
	{
		GetRendererModule().PerFrameCleanupIfSkipRenderer();
		return;
	}
	TArray<TUniquePtr<FSceneViewFamilyContext>> Families;
	TArray<FSceneViewFamily*> Raw;
	FIntPoint Size(0, 0);
	bool bAlike = true;			// a family has one resolution fraction, and is HDR or not
	for (const FSMView* View : Views)
	{
		Size = FIntPoint(Size.X + View->Format.Width, FMath::Max(Size.Y, View->Format.Height));
		bAlike &= View->Resolution == Views[0]->Resolution && View->Format.bHdr == Views[0]->Format.bHdr;
	}
	if (CVarOneFamily.GetValueOnGameThread() && Views.Num() > 1 && bAlike && Size.X <= int32(GetMax2DTextureDimension()))
	{
		if (!Shared || Shared->SizeX != Size.X || Shared->SizeY != Size.Y)
		{
			Shared = FSMView::MakeTarget(Size);
		}
		Families.Add(FSMView::MakeFamily(Views, Shared, Reef, true, Aquarium->GetExposureBias()));
		Raw.Add(Families.Last().Get());
	}
	else
	{
		for (FSMView* View : Views)
		{
			Families.Add(FSMView::MakeFamily(MakeArrayView(&View, 1), View->Target.Get(), Reef, Families.IsEmpty(), Aquarium->GetExposureBias()));
			Raw.Add(Families.Last().Get());
		}
	}
	GetRendererModule().BeginRenderingViewFamilies(SceneCanvas, Raw);
	for (FSMView* View : Views)
	{
		Aquarium->Submit(*View);
	}
}
