#pragma once

#include "CoreMinimal.h"
#include "SceneTypes.h"
#include "SMConvert.h"
#include "SMEncoder.h"
#include "SMHdr.h"
#include "UObject/StrongObjectPtr.h"

class FSceneViewFamilyContext;
class UTextureRenderTarget2D;

/** The glass of one screen as one eye sees it, in Unreal centimetres. */
struct FSMGlass
{
	FVector Eye = FVector::ZeroVector;
	FMatrix Rotation = FMatrix::Identity;		// world to view: the screen's own normal, not the way to its centre
	FMatrix Projection = FMatrix::Identity;		// off-axis; near plane on the glass, far plane at infinity
	FRotator Facing = FRotator::ZeroRotator;
	float Distance = 0.f;						// eye to glass, which is the near plane
	float Fov = 0.f;

	/** World metres, as control sends them. False when the corners do not make a window in front of the eye. */
	bool Set(const FVector& Eye, const FVector& LowerLeft, const FVector& LowerRight, const FVector& UpperLeft);
};

/** One screen's window into the world: what it renders into, the renderer's memory of it, and its video. */
struct FSMView
{
	FSMVideoFormat Format;
	FSMGlass Glass;
	float Resolution = 0.5f;
	FSMHdrLook Hdr;							// of an HDR view (Format.bHdr)
	TSharedPtr<const FSMPanel, ESPMode::ThreadSafe> Panel;		// text over an HDR view (op view_panel), or none
	bool bCut = true;						// the next frame has nothing to do with the last
	int32 FramesDrawn = 0;

	TStrongObjectPtr<UTextureRenderTarget2D> Target;
	TStrongObjectPtr<UTextureRenderTarget2D> Drawn;		// where its last frame is: its own target, or the one it shares
	FIntPoint DrawnAt = FIntPoint::ZeroValue;
	FSceneViewStateReference State;
	TSharedPtr<FSMEncoder, ESPMode::ThreadSafe> Encoder;

	void Make(UWorld* World, const FIPv4Endpoint& Service);
	~FSMView();

	static UTextureRenderTarget2D* MakeTarget(FIntPoint Size);
	/** One view family of these windows, side by side in the target, ready to render. All of them HDR, or none. */
	static TUniquePtr<FSceneViewFamilyContext> MakeFamily(TConstArrayView<FSMView*> Windows, UTextureRenderTarget2D* Into, UWorld* World, bool bFirst,
		const TOptional<float>& ExposureBias);

private:
	void AddTo(FSceneViewFamilyContext& Family, UWorld* World, const TOptional<float>& ExposureBias);
};
