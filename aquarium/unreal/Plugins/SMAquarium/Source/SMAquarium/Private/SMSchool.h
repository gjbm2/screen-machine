#pragma once

#include "Components/InstancedStaticMeshComponent.h"
#include "SMSchool.generated.h"

struct FSMMoment;

/** Every animal of one species: one instance per slot of its pool. A variant with a mesh of its own (<mesh>_v1, _v2 ...) is
 *  a second school over the same pool, and each draws only its own animals. Its material reads eighteen floats an
 *  instance (docs/AQUARIUM.md section 3): each swim value now and in the frame drawn before, seed and variant, the spine likewise.
 *  A species with numbers of its own has them after those, each now and before too. */
UCLASS()
class USMSchoolComponent : public UInstancedStaticMeshComponent
{
	GENERATED_BODY()

public:
	USMSchoolComponent();

	/** After the mesh is set and the component registered. */
	void MakePool(uint16 InSpecies, int32 Capacity, int32 InExtra, int32 InLook, const TArray<int32>& InLooks);

	/** Moves every animal to that moment. bSnap: the frame before is no use as "previous" (a new link, a long gap). */
	void Pose(const FSMMoment& Moment, bool bSnap);

	/** Where an animal of the pool was last put, and its Amp. False when it is not there. */
	bool Find(int32 Index, FTransform& Out, float& OutAmp) const;

	uint16 Species = 0;

private:
	enum EFloat { Phase, PrevPhase, Amp, PrevAmp, Bend, PrevBend, Pect, PrevPect, PectAmp, PrevPectAmp, Seed, Variant, K1, PrevK1, K2, PrevK2, K3, PrevK3, NumFloats };

	int32 Extra = 0;				// numbers of the species' own
	int32 Stride = NumFloats;		// floats an instance
	int32 Look = 0;					// the variant whose mesh this is; 0 also draws the variants without one
	TArray<int32> Looks;			// the variants that have a mesh of their own

	void TakeRoster(const FSMMoment& Moment, uint32 FirstSlot);
	void Keep(float* F) const;

	TArray<FTransform> Now;
	TArray<FTransform> Before;
	TArray<float> Floats;
	TArray<float> Scales;			// 0: nobody in that slot
	uint32 RosterEpoch = 0;
};
