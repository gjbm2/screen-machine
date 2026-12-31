#include "SMSeaTexture.h"

#include "RenderingThread.h"
#include "SMSea.h"
#include "TextureResource.h"

class FSMSeaTextureResource : public FTextureResource
{
public:
	FSMSeaTextureResource(const USMSeaTexture& Owner) : Map(Owner.Map)
	{
		bSRGB = false;
		bIgnoreGammaConversions = true;
	}

	virtual void InitRHI(FRHICommandListBase& RHICmdList) override
	{
		TextureRHI = SMSea::GetMap(Map);
		// the surface is seen almost edge on
		SamplerStateRHI = GetOrCreateSamplerState(FSamplerStateInitializerRHI(SF_AnisotropicLinear, AM_Wrap, AM_Wrap, AM_Wrap, 0, 8));
		// what materials read. UTexture::UpdateResource hands it over just before this; when the resource is made it is not there yet
		if (ensure(TextureReferenceRHI.IsValid()))
		{
			RHICmdList.UpdateTextureReference(TextureReferenceRHI, TextureRHI);
		}
		SMSea::CountUsers(1);
		bCounted = true;
	}

	virtual void ReleaseRHI() override
	{
		if (bCounted)
		{
			SMSea::CountUsers(-1);
			bCounted = false;
		}
		if (TextureReferenceRHI.IsValid())
		{
			RHIClearTextureReference(TextureReferenceRHI);
		}
		FTextureResource::ReleaseRHI();
	}

	virtual uint32 GetSizeX() const override { return TextureRHI ? TextureRHI->GetSizeX() : 1; }
	virtual uint32 GetSizeY() const override { return TextureRHI ? TextureRHI->GetSizeY() : 1; }

private:
	ESMSeaMap Map;
	bool bCounted = false;
};

USMSeaTexture::USMSeaTexture()
{
	SRGB = false;
	NeverStream = true;
	CompressionSettings = TC_HDR;
}

FTextureResource* USMSeaTexture::CreateResource()
{
	// the maps are there, and calm, before the resource asks for one
	SMSea::MakeMaps();
	return new FSMSeaTextureResource(*this);
}

float USMSeaTexture::GetSurfaceWidth() const
{
	return float(SMSea::GetSize(Map).X);
}

float USMSeaTexture::GetSurfaceHeight() const
{
	return float(SMSea::GetHeight(Map));
}

uint32 USMSeaTexture::GetSurfaceArraySize() const
{
	return uint32(SMSea::GetSize(Map).Y);
}
