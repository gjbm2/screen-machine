#pragma once

#include "Components/StaticMeshComponent.h"
#include "SMProtocol.h"
#include "SMSchool.generated.h"

struct FSMMoment;
struct FSMSnapshot;
struct FInstancedStaticMeshSceneProxyDesc;

/** (Not USMSchoolComponent any more, which a trial level still has an old one of: Unreal stops when a saved one does not fit the class.)
 *  Every animal of one species: one instance per slot of its pool. A variant with a mesh of its own (<mesh>_v1, _v2 ...) is
 *  a second school over the same pool, and each draws only its own animals. The graphics card places them itself, from the service's
 *  records as they came (SMSchool.usf): ten thousand fish cost the processor next to nothing. Its material reads eighteen floats an
 *  instance (docs/AQUARIUM.md section 3): each swim value now and in the frame drawn before, seed and variant, the spine likewise.
 *  A species with numbers of its own has them after those, each now and before too. */
UCLASS()
class USMPoolComponent : public UStaticMeshComponent
{
	GENERATED_BODY()

public:
	USMPoolComponent();

	/** After the mesh is set and before the component is registered. */
	void MakePool(uint16 InSpecies, int32 Capacity, int32 InExtra, int32 InLook, const TArray<int32>& InLooks);

	/** Moves every animal to that moment. bSnap: the frame before is no use as "previous" (a new link, a long gap). */
	void Pose(const FSMMoment& Moment, bool bSnap);

	/** Where an animal of the pool is at that moment, and its Amp. False when it is not there. */
	bool Find(const FSMMoment& Moment, int32 Index, FTransform& Out, float& OutAmp) const;

	virtual FBoxSphereBounds CalcBounds(const FTransform& LocalToWorld) const override;
	virtual FPrimitiveSceneProxy* CreateSceneProxy() override;
	virtual FMatrix GetRenderMatrix() const override { return GetComponentTransform().ToMatrixWithScale(); }
	virtual void CollectPSOPrecacheData(const FPSOPrecacheParams& Params, FMaterialInterfacePSOPrecacheParamsList& Out) override;
	virtual bool SupportsStaticLighting() const override { return false; }
	virtual bool ShouldCreatePhysicsState() const override { return false; }

	uint16 Species = 0;

protected:
	virtual FPrimitiveSceneProxy* CreateStaticMeshSceneProxy(Nanite::FMaterialAudit& NaniteMaterials, bool bCreateNanite) override;

private:
	enum EFloat { Phase, PrevPhase, Amp, PrevAmp, Bend, PrevBend, Pect, PrevPect, PectAmp, PrevPectAmp, Seed, Variant, K1, PrevK1, K2, PrevK2, K3, PrevK3, NumFloats };

	/** What the shader needs to know of both ticks. */
	struct FTicks
	{
		const SM::FRec* A = nullptr;
		const SM::FRec* B = nullptr;
		const int8* OwnA = nullptr;
		const int8* OwnB = nullptr;
		uint32 First = 0;
		int32 Count = 0, Own = 0, OwnStride = 0;
	};
	bool Ticks(const FSMMoment& Moment, FTicks& Out) const;
	void TakeRoster(const FSMMoment& Moment, uint32 FirstSlot);
	void KeepInside(const FTicks& T);
	void Describe(FInstancedStaticMeshSceneProxyDesc& Desc) const;

	int32 Slots = 0;
	int32 Extra = 0;				// numbers of the species' own
	int32 Look = 0;					// the variant whose mesh this is; 0 also draws the variants without one
	TArray<int32> Looks;			// the variants that have a mesh of their own

	TArray<FVector4f> Roster;		// scale (0: nobody in that slot), seed, variant
	uint32 RosterEpoch = 0;
	double Largest = 0.0;			// the largest scale among them
	FBox Room = FBox(ForceInit);	// what the renderer is told: a box with room to spare, so it is seldom a new one
	TSharedPtr<class FSMSchoolKept, ESPMode::ThreadSafe> Kept;		// on the card: every animal as it was last drawn
};
