#pragma once

#include "Engine/GameViewportClient.h"
#include "Engine/TextureRenderTarget2D.h"
#include "SMViewportClient.generated.h"

/** Draws the service's views into their own targets instead of a player's into the window. With no link it is the
 *  engine's own viewport client. */
UCLASS()
class USMViewportClient : public UGameViewportClient
{
	GENERATED_BODY()

public:
	virtual void Draw(FViewport* InViewport, FCanvas* SceneCanvas) override;

private:
	UPROPERTY(Transient)
	TObjectPtr<UTextureRenderTarget2D> Shared;		// all the windows side by side, when they are drawn as one family
};
