#pragma once

#include "CoreMinimal.h"
#include "SceneViewExtension.h"

/** How one view's HDR picture is placed (view_open's "hdr"). */
struct FSMHdrLook
{
	float White = 203.f;		// nits of what SDR calls white
	float Peak = 1000.f;		// nits, the most a highlight may have
	float Gain = 1.f;			// the room's brightness, 0 to 1, on code values as stream_service does it (op view_gain)

	bool IsGood() const { return White >= 50.f && White <= 1000.f && Peak >= White && Peak <= 10000.f && Gain >= 0.f && Gain <= 1.f; }
	bool operator==(const FSMHdrLook& Other) const { return White == Other.White && Peak == Other.Peak && Gain == Other.Gain; }
};

/** The one thing an HDR family has that an SDR one has not. The engine's tonemap pass leaves its film curve out (SCS_FinalColorHDR); after it,
 *  before FXAA, this puts on the curve SDR has, opens what that squeezes near white, and writes PQ in BT.2020 (SMHdr.usf).
 *  It is given to a family by hand and registered nowhere, so no other picture of this engine ever meets it. */
class FSMHdrExtension : public ISceneViewExtension, public TSharedFromThis<FSMHdrExtension, ESPMode::ThreadSafe>
{
public:
	/** Game thread, before the family is drawn: by the view's own memory, since the renderer makes its own copies of the views. */
	void Add(uint32 ViewKey, const FSMHdrLook& Look) { Looks.Add(ViewKey, Look); }

	virtual void SetupViewFamily(FSceneViewFamily&) override {}
	virtual void SetupView(FSceneViewFamily&, FSceneView&) override {}
	virtual void BeginRenderViewFamily(FSceneViewFamily&) override {}
	virtual void SubscribeToPostProcessingPass(EPostProcessingPass Pass, const FSceneView& View, FPostProcessingPassDelegateArray& Callbacks, bool bIsPassEnabled) override;

private:
	FScreenPassTexture Draw(FRDGBuilder& Graph, const FSceneView& View, const FPostProcessMaterialInputs& Inputs);

	TMap<uint32, FSMHdrLook> Looks;
};
