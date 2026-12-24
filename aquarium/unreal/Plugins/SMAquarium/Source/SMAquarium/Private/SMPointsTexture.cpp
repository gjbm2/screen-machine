#include "SMPointsTexture.h"

#include "RenderingThread.h"
#include "SMShape.h"
#include "SMStateLink.h"
#include "TextureResource.h"
#include <atomic>

namespace
{
	constexpr int32 PointsWidth = SM::ShapeMaxWidth, PointsRows = SM::ShapeRows;		// the texture, and a picture's rows in memory
	constexpr uint32 PointsPitch = PointsWidth * sizeof(FVector4f);

	/** One frame's rows. */
	struct FPointsPicture
	{
		TArray<FVector4f> Values;
		bool bHas[PointsRows] = {};		// the others are zero
		int32 Width = 0;				// points in each row that are current
		int32 Top = 0;					// rows from here on have nothing
	};
	using FPointsPicturePtr = TSharedPtr<FPointsPicture, ESPMode::ThreadSafe>;

	/** Rows of the lower half, all from one picture: the frame before, or the new one again after a cut. */
	struct FPointsRun
	{
		int32 First, Count;
		bool bCut;
	};

	class FPointsMap : public FRenderResource
	{
	public:
		FTextureRHIRef Texture;
		virtual void ReleaseRHI() override { Texture.SafeRelease(); }
	};
	TGlobalResource<FPointsMap> PointsMap;		// render thread
	std::atomic<int32> PointsUsers = 0;

	// game thread
	TArray<FPointsPicturePtr> Pictures;			// used over and over
	FPointsPicturePtr LastPicture;
	bool bHolding = false;						// the lower half is as the upper one
}

static void UploadRows(FRHICommandListImmediate& RHICmdList, const FPointsPicture& From, int32 First, int32 Count, int32 To)
{
	if (Count <= 0 || From.Width <= 0)
	{
		return;
	}
	RHICmdList.UpdateTexture2D(PointsMap.Texture, 0, FUpdateTextureRegion2D(0, To, 0, 0, From.Width, Count), PointsPitch,
		reinterpret_cast<const uint8*>(From.Values.GetData() + First * PointsWidth));
}

/** Rows: only so many from the top are sent; the rest hold nothing in either picture. */
static void UploadPicture(const FPointsPicturePtr& Now, const FPointsPicturePtr& Before, TArray<FPointsRun>&& Runs, int32 Rows)
{
	ENQUEUE_RENDER_COMMAND(SMPointsUpload)([Now, Before, Rows, Runs = MoveTemp(Runs)](FRHICommandListImmediate& RHICmdList)
	{
		if (PointsMap.Texture)
		{
			UploadRows(RHICmdList, *Now, 0, Rows, 0);
			for (const FPointsRun& Run : Runs)
			{
				UploadRows(RHICmdList, Run.bCut ? *Now : *Before, Run.First, FMath::Min(Run.Count, Rows - Run.First), PointsRows + Run.First);
			}
		}
	});
}

/** One row, Alpha of the way from A to B, which have the same width. Every value goes straight across: a scene that sends an angle
 *  sends its sine and cosine. */
static void BlendRow(FVector4f* Out, const FSMShape& A, const FSMShape& B, int32 Row, float Alpha)
{
	const int16* From = A.Values.GetData() + A.At[Row];
	const int16* To = B.Values.GetData() + B.At[Row];
	const float ScaleA = A.Range[Row] / 32767.f, ScaleB = B.Range[Row] / 32767.f;
	const VectorRegister4Float ShareA = VectorSetFloat1(ScaleA * (1.f - Alpha)), ShareB = VectorSetFloat1(ScaleB * Alpha);
	for (int32 I = 0; I < B.Width; ++I)
	{
		VectorStore(VectorMultiplyAdd(VectorLoadSRGBA16N(From + I * 4), ShareA, VectorMultiply(VectorLoadSRGBA16N(To + I * 4), ShareB)), &Out[I].X);
	}
}

void SMPoints::Pose(const FSMShapeRing& Shapes, const FSMMoment& Moment, bool bSnap)
{
	if (PointsUsers == 0)
	{
		LastPicture.Reset();
		Pictures.Empty();
		return;
	}
	FSMShapePtr A, B;
	TArray<FSMShapePtr> Passed;
	Shapes.Get(Moment, A, B, Passed);
	if (!B)
	{
		B = A;		// its STATE is here and the points are still on their way
	}
	if (!B)
	{
		if (LastPicture && !bHolding)
		{
			TArray<FPointsRun> Whole;
			Whole.Add({0, PointsRows, true});
			UploadPicture(LastPicture, LastPicture, MoveTemp(Whole), LastPicture->Top);		// it stands still
			bHolding = true;
		}
		return;
	}

	FPointsPicturePtr Now;
	for (const FPointsPicturePtr& Each : Pictures)
	{
		if (Each.IsUnique())
		{
			Now = Each;
			break;
		}
	}
	if (!Now)
	{
		Now = MakeShared<FPointsPicture, ESPMode::ThreadSafe>();
		Now->Values.SetNumZeroed(PointsWidth * PointsRows);
		Pictures.Add(Now);
	}
	// another scene's rows have another width: nothing of the frame before is of use then
	const bool bSameWidth = LastPicture && LastPicture->Width == B->Width;
	Now->Width = B->Width;
	Now->Top = 0;

	TArray<FPointsRun> Runs;
	for (int32 Row = 0; Row < PointsRows; ++Row)
	{
		FVector4f* Out = Now->Values.GetData() + Row * PointsWidth;
		const bool bHas = B->Has(Row);
		if (bHas)
		{
			const bool bAlone = B->bJumped[Row] || !A || !A->Has(Row) || A->Width != B->Width;
			Now->Top = Row + 1;
			BlendRow(Out, bAlone ? *B : *A, *B, Row, bAlone ? 1.f : Moment.Alpha);
		}
		else if (Now->bHas[Row])
		{
			FMemory::Memzero(Out, PointsPitch);
		}
		Now->bHas[Row] = bHas;

		const bool bCut = bSnap || !bSameWidth || !bHas || !LastPicture->bHas[Row]
			|| Passed.ContainsByPredicate([Row](const FSMShapePtr& Shape) { return Shape->bJumped[Row]; });
		if (Runs.Num() && Runs.Last().bCut == bCut)
		{
			++Runs.Last().Count;
		}
		else
		{
			Runs.Add({Row, 1, bCut});
		}
	}
	// rows that had something the frame before and have nothing now are sent once more, as zeros
	UploadPicture(Now, LastPicture, MoveTemp(Runs), FMath::Max(Now->Top, LastPicture ? LastPicture->Top : 0));
	LastPicture = Now;
	bHolding = false;
}

class FSMPointsTextureResource : public FTextureResource
{
public:
	FSMPointsTextureResource()
	{
		bSRGB = false;
		bIgnoreGammaConversions = true;
	}

	virtual void InitRHI(FRHICommandListBase& RHICmdList) override
	{
		TextureRHI = PointsMap.Texture;
		SamplerStateRHI = GetOrCreateSamplerState(FSamplerStateInitializerRHI(SF_Point, AM_Clamp, AM_Clamp, AM_Clamp));
		// what materials read; as in SMSeaTexture.cpp
		if (ensure(TextureReferenceRHI.IsValid()))
		{
			RHICmdList.UpdateTextureReference(TextureReferenceRHI, TextureRHI);
		}
		++PointsUsers;
		bCounted = true;
	}

	virtual void ReleaseRHI() override
	{
		if (bCounted)
		{
			--PointsUsers;
			bCounted = false;
		}
		if (TextureReferenceRHI.IsValid())
		{
			RHIClearTextureReference(TextureReferenceRHI);
		}
		FTextureResource::ReleaseRHI();
	}

	virtual uint32 GetSizeX() const override { return PointsWidth; }
	virtual uint32 GetSizeY() const override { return PointsRows * 2; }

private:
	bool bCounted = false;
};

USMPointsTexture::USMPointsTexture()
{
	SRGB = false;
	NeverStream = true;
	CompressionSettings = TC_HDR;
}

FTextureResource* USMPointsTexture::CreateResource()
{
	// the texture is there, and zero, before the resource asks for it
	ENQUEUE_RENDER_COMMAND(SMPointsMake)([](FRHICommandListImmediate& RHICmdList)
	{
		if (!PointsMap.Texture)
		{
			PointsMap.Texture = RHICmdList.CreateTexture(FRHITextureCreateDesc::Create2D(TEXT("SM.Points"), PointsWidth, PointsRows * 2, PF_A32B32G32R32F)
				.SetFlags(ETextureCreateFlags::ShaderResource).SetInitialState(ERHIAccess::SRVMask));
			FPointsPicture Zero;
			Zero.Values.SetNumZeroed(PointsWidth * PointsRows);
			Zero.Width = PointsWidth;
			UploadRows(RHICmdList, Zero, 0, PointsRows, 0);
			UploadRows(RHICmdList, Zero, 0, PointsRows, PointsRows);
		}
	});
	return new FSMPointsTextureResource();
}

float USMPointsTexture::GetSurfaceWidth() const
{
	return float(PointsWidth);
}

float USMPointsTexture::GetSurfaceHeight() const
{
	return float(PointsRows * 2);
}
