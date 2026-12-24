#pragma once

#include "Engine/Texture.h"
#include "SMPointsTexture.generated.h"

class FSMShapeRing;
struct FSMMoment;

/** The points that soft things' vertices are placed from (SMShape.h; aquarium/handover/jellies-contract.md section 1): 2048 x 160, four
 *  floats each, Unreal's centimetres. Rows 0-79: the frame being drawn. Rows 80-159: what they were in the frame drawn before.
 *  A row holds as many points as its message said, from the left; what lies beyond them is not kept current, and a material never reads it.
 *  Nothing is made, blended or sent to the GPU unless a material that is loaded reads it. */
namespace SMPoints
{
	/** Game thread, once a frame before the views are drawn: the points at that moment. bSnap: as in USMSchoolComponent::Pose. */
	void Pose(const FSMShapeRing& Shapes, const FSMMoment& Moment, bool bSnap);
}

/** An asset that stands for the points, so that a material can name them; it holds none itself. Read it with
 *  Points.Load(int3(X, Y, 0)) in a Custom node, in the vertex shader too. */
UCLASS(BlueprintType, hidecategories = Object)
class USMPointsTexture : public UTexture
{
	GENERATED_BODY()

public:
	USMPointsTexture();

	virtual FTextureResource* CreateResource() override;
	virtual EMaterialValueType GetMaterialType() const override { return MCT_Texture2D; }
	virtual ETextureClass GetTextureClass() const override { return ETextureClass::Other2DNoSource; }
	virtual float GetSurfaceWidth() const override;
	virtual float GetSurfaceHeight() const override;
	virtual float GetSurfaceDepth() const override { return 0.f; }
	virtual uint32 GetSurfaceArraySize() const override { return 0; }
};
