#pragma once

#include "Engine/Texture.h"
#include "SMSeaTexture.generated.h"

/** The sea's maps (SMSea.h), each an array of textures. */
UENUM(BlueprintType)
enum class ESMSeaMap : uint8
{
	Move,			// xyz: how far the surface has moved, m; a: gusts, gusts, the swell's height. One slice a tile
	MoveBefore,		// the same in the last frame
	Slope,			// xy: slope, z: spread or pinched, w: foam
	Caustic,		// rgb: refracted sunlight, 1 = calm water. One slice a depth
	Wake,			// a boat's waves (SMWake.h): height, slopes, smoothness; how the surface curves; numbers about the boat
	WakeBefore,		// the same in the last frame
	Wash,			// r: the bubbles its propeller leaves, from the side
	Count UMETA(Hidden)
};

/** An asset that stands for one of the sea's maps, so that a material can name it. It holds no picture: aq_sea.py makes one for
 *  each map, and all that name the same map share what the plug-in draws. */
UCLASS(BlueprintType, hidecategories = Object)
class USMSeaTexture : public UTexture
{
	GENERATED_BODY()

public:
	USMSeaTexture();

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Sea")
	ESMSeaMap Map = ESMSeaMap::Move;

	virtual FTextureResource* CreateResource() override;
	virtual EMaterialValueType GetMaterialType() const override { return MCT_Texture2DArray; }
	virtual ETextureClass GetTextureClass() const override { return ETextureClass::Other2DNoSource; }
	virtual float GetSurfaceWidth() const override;
	virtual float GetSurfaceHeight() const override;
	virtual float GetSurfaceDepth() const override { return 0.f; }
	virtual uint32 GetSurfaceArraySize() const override;
};
