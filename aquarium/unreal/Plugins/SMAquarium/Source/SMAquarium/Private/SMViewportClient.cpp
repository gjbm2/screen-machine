#include "SMViewportClient.h"

#include "CanvasTypes.h"
#include "Engine/World.h"
#include "EngineModule.h"
#include "RendererInterface.h"
#include "SceneView.h"
#include "SMSubsystem.h"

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
	for (FSMView* View : Views)
	{
		Families.Add(View->MakeFamily(Reef, Families.IsEmpty(), Aquarium->GetExposureBias()));
		Raw.Add(Families.Last().Get());
	}
	GetRendererModule().BeginRenderingViewFamilies(SceneCanvas, Raw);
	for (FSMView* View : Views)
	{
		Aquarium->Submit(*View);
	}
}
