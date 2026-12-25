#include "SMSchool.h"

#include "SMStateLink.h"

USMSchoolComponent::USMSchoolComponent()
{
	Mobility = EComponentMobility::Movable;
	SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SetCanEverAffectNavigation(false);
	SetGenerateOverlapEvents(false);
	bDisableCollision = true;
	// a school is far too small and quick for the surface cache: it only takes light
	bAffectDynamicIndirectLighting = false;
	bAffectDistanceFieldLighting = false;
	// without these an instance reports no travel, and TSR smears every fish
	SetHasPerInstancePrevTransforms(true);
	bWorldPositionOffsetWritesVelocity = true;
}

void USMSchoolComponent::MakePool(uint16 InSpecies, int32 Capacity, int32 InExtra, int32 InLook, const TArray<int32>& InLooks)
{
	Species = InSpecies;
	Extra = InExtra;
	Stride = NumFloats + 2 * Extra;
	Look = InLook;
	Looks = InLooks;
	SetNumCustomDataFloats(Stride);
	Now.Init(FTransform(FQuat::Identity, FVector::ZeroVector, FVector::ZeroVector), Capacity);
	Before = Now;
	Floats.SetNumZeroed(Capacity * Stride);
	Scales.SetNumZeroed(Capacity);
	AddInstances(Now, false, true, false);
}

void USMSchoolComponent::TakeRoster(const FSMMoment& Moment, uint32 FirstSlot)
{
	RosterEpoch = Moment.Roster->Epoch;
	FMemory::Memzero(Scales.GetData(), Scales.Num() * sizeof(float));
	for (const SM::FRosterRow& Row : Moment.Roster->Rows)
	{
		const int64 I = int64(Row.Slot) - FirstSlot;
		const int32 Wants = Looks.Contains(int32(Row.Variant)) ? int32(Row.Variant) : 0;
		if (Row.Species == Species && Wants == Look && Scales.IsValidIndex(I))
		{
			Scales[I] = Row.Scale;
			Floats[I * Stride + Seed] = float(Row.Seed / 4294967296.0);
			Floats[I * Stride + Variant] = Row.Variant;
		}
	}
}

bool USMSchoolComponent::Find(int32 Index, FTransform& Out, float& OutAmp) const
{
	if (!Now.IsValidIndex(Index) || Now[Index].GetScale3D().X == 0.0)
	{
		return false;
	}
	Out = Now[Index];
	OutAmp = Floats[Index * NumFloats + Amp];
	return true;
}

/** Turns as u16, the short way round from A to B. */
static float Turns(uint16 A, uint16 B, float Alpha)
{
	return FMath::Frac((A + int16(uint16(B - A)) * Alpha) / 65536.f);
}

static float Mix(int32 A, int32 B, float Alpha, float Full, float Least)
{
	return FMath::Clamp((A + (B - A) * Alpha) / Full, Least, 1.f);
}

/** What moves goes in pairs, this frame's and the last one's: the last one's are this frame's now. */
void USMSchoolComponent::Keep(float* F) const
{
	for (int32 V = 0; V < Stride; V += 2)
	{
		if (V != Seed)
		{
			F[V + 1] = F[V];
		}
	}
}

void USMSchoolComponent::Pose(const FSMMoment& Moment, bool bSnap)
{
	const auto IsOurs = [this](const FSMSnapshot::FPool& Pool) { return Pool.Species == Species; };
	const FSMSnapshot::FPool* PoolB = Moment.B->Pools.FindByPredicate(IsOurs);
	if (!PoolB)
	{
		return;
	}
	if (RosterEpoch != Moment.Roster->Epoch)
	{
		TakeRoster(Moment, PoolB->First);
	}
	// the records of every tick passed since the last frame, for teleports a slower picture would step over
	TArray<const SM::FRec*, TInlineAllocator<4>> Passed;
	const auto SameShape = [PoolB, &IsOurs](const FSMSnapshot& Snap) -> const SM::FRec*
	{
		const FSMSnapshot::FPool* Pool = Snap.Pools.FindByPredicate(IsOurs);
		return Pool && Pool->First == PoolB->First && Pool->Count == PoolB->Count ? Snap.Records.GetData() + Pool->At : nullptr;
	};
	for (const FSMSnapshotPtr& Snap : Moment.Passed)
	{
		if (const SM::FRec* Records = SameShape(*Snap))
		{
			Passed.Add(Records);
		}
	}
	const SM::FRec* RecsB = Moment.B->Records.GetData() + PoolB->At;
	const SM::FRec* RecsA = SameShape(*Moment.A);
	const FSMSnapshot::FPool* PoolA = Moment.A->Pools.FindByPredicate(IsOurs);
	const int32 Own = FMath::Min(Extra, PoolB->Extra);		// what the service sends of them; the rest stay 0
	const int8* OwnB = Own ? Moment.B->Extras.GetData() + PoolB->ExtraAt : nullptr;
	const int8* OwnA = Own && RecsA && PoolA->Extra == PoolB->Extra ? Moment.A->Extras.GetData() + PoolA->ExtraAt : OwnB;
	if (!RecsA)
	{
		RecsA = RecsB;
	}

	const int32 Count = FMath::Min<int32>(PoolB->Count, Now.Num());
	for (int32 I = 0; I < Now.Num(); ++I)
	{
		Before[I] = Now[I];
		float* F = &Floats[I * Stride];
		Keep(F);
		if (I >= Count || Scales[I] <= 0.f || (RecsB[I].Flags & SM::Hidden))
		{
			Now[I].SetScale3D(FVector::ZeroVector);
			Before[I] = Now[I];
			continue;
		}
		const SM::FRec& B = RecsB[I];
		const bool bJump = (B.Flags & SM::Teleport) || (RecsA[I].Flags & SM::Hidden);
		const SM::FRec& A = bJump ? B : RecsA[I];
		const float T = bJump ? 1.f : Moment.Alpha;

		const FQuat4f QA(A.Q[0], A.Q[1], A.Q[2], A.Q[3]);
		FQuat4f QB(B.Q[0], B.Q[1], B.Q[2], B.Q[3]);
		if ((QA | QB) < 0.f)
		{
			QB = QB * -1.f;
		}
		FQuat4f Q = QA * (1.f - T) + QB * T;
		Q.Normalize();
		Now[I].SetRotation(FQuat(Q));
		Now[I].SetTranslation(FVector(FMath::Lerp(FVector3f(A.P[0], A.P[1], A.P[2]), FVector3f(B.P[0], B.P[1], B.P[2]), T)));
		Now[I].SetScale3D(FVector(Scales[I]));

		F[Phase] = Turns(A.Phase, B.Phase, T);
		F[Pect] = Turns(A.Pect, B.Pect, T);
		F[Amp] = Mix(A.Amp, B.Amp, T, 255.f, 0.f);
		F[PectAmp] = Mix(A.PectAmp, B.PectAmp, T, 255.f, 0.f);
		F[Bend] = Mix(A.Bend, B.Bend, T, 127.f, -1.f);
		for (int32 C = 0; C < 3; ++C)
		{
			F[K1 + 2 * C] = Mix(A.K[C], B.K[C], T, 127.f, -1.f);
		}
		for (int32 E = 0; E < Own; ++E)
		{
			const int32 At = I * PoolB->Extra + E;
			F[NumFloats + 2 * E] = Mix(bJump ? OwnB[At] : OwnA[At], OwnB[At], T, 127.f, -1.f);
		}

		const bool bCut = bSnap || Before[I].GetScale3D().X == 0.0
			|| Passed.ContainsByPredicate([I](const SM::FRec* Records) { return (Records[I].Flags & SM::Teleport) != 0; });
		if (bCut)
		{
			Before[I] = Now[I];
			Keep(F);
		}
	}
	// every instance, every frame: the renderer repeats a stored velocity that is not overwritten
	BatchUpdateInstancesTransforms(0, Now, Before, false, false, true);
	SetCustomData(0, Now.Num() - 1, Floats, false);
}
