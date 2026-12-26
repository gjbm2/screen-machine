#include "SMSchool.h"

#include "Engine/StaticMesh.h"
#include "GlobalShader.h"
#include "GPUSceneWriter.h"
#include "InstanceDataSceneProxy.h"
#include "InstancedStaticMeshComponentHelper.h"
#include "InstancedStaticMeshSceneProxyDesc.h"
#include "NaniteSceneProxy.h"
#include "PrimitiveSceneDesc.h"
#include "RenderGraphUtils.h"
#include "StaticMeshComponentLODInfo.h"
#include "SceneInterface.h"
#include "ShaderCompilerCore.h"
#include "ShaderParameterStruct.h"
#include "SystemTextures.h"
#include "SMStateLink.h"

static_assert(sizeof(SM::FRec) == 32, "SMSchool.usf reads it as eight words");

class FSMSchoolPlaceCS : public FGlobalShader
{
	DECLARE_GLOBAL_SHADER(FSMSchoolPlaceCS);
	SHADER_USE_PARAMETER_STRUCT(FSMSchoolPlaceCS, FGlobalShader);
	BEGIN_SHADER_PARAMETER_STRUCT(FParameters, )
		SHADER_PARAMETER_RDG_BUFFER_SRV(StructuredBuffer<FRec>, RecsA)
		SHADER_PARAMETER_RDG_BUFFER_SRV(StructuredBuffer<FRec>, RecsB)
		SHADER_PARAMETER_RDG_BUFFER_SRV(StructuredBuffer<uint>, OwnA)
		SHADER_PARAMETER_RDG_BUFFER_SRV(StructuredBuffer<uint>, OwnB)
		SHADER_PARAMETER_RDG_BUFFER_SRV(StructuredBuffer<float4>, Roster)
		SHADER_PARAMETER_RDG_BUFFER_SRV(StructuredBuffer<uint>, Cuts)
		SHADER_PARAMETER_RDG_BUFFER_UAV(RWStructuredBuffer<float4>, Kept)
		SHADER_PARAMETER(float, Alpha)
		SHADER_PARAMETER(uint32, Snap)
		SHADER_PARAMETER(uint32, Slots)
		SHADER_PARAMETER(uint32, Count)
		SHADER_PARAMETER(uint32, Own)
		SHADER_PARAMETER(uint32, OwnStride)
		SHADER_PARAMETER(uint32, KeptStride)
		SHADER_PARAMETER(uint32, PrimitiveId)
		SHADER_PARAMETER(uint32, InstanceOffset)
		SHADER_PARAMETER(uint32, CustomFloats)
		SHADER_PARAMETER(uint32, PayloadFlags)
		SHADER_PARAMETER_STRUCT_INCLUDE(FGPUSceneWriterParameters, Writer)		// the uniform buffer alone does not bind (5.9)
	END_SHADER_PARAMETER_STRUCT()

	static bool ShouldCompilePermutation(const FGlobalShaderPermutationParameters& Parameters)
	{
		return IsFeatureLevelSupported(Parameters.Platform, ERHIFeatureLevel::SM6);
	}
	static void ModifyCompilationEnvironment(const FGlobalShaderPermutationParameters& Parameters, FShaderCompilerEnvironment& Out)
	{
		FGlobalShader::ModifyCompilationEnvironment(Parameters, Out);
		Out.SetDefine(TEXT("VF_SUPPORTS_PRIMITIVE_SCENE_DATA"), 1);
		Out.SetDefine(TEXT("USE_GPU_SCENE_DATA_RW"), 1);
		Out.SetDefine(TEXT("REC_HIDDEN"), uint32(SM::Hidden));
		Out.SetDefine(TEXT("REC_TELEPORT"), uint32(SM::Teleport));
	}
};
IMPLEMENT_GLOBAL_SHADER(FSMSchoolPlaceCS, "/Plugin/SMAquarium/Private/SMSchool.usf", "PlaceCS", SF_Compute);

/** The render thread's. */
class FSMSchoolKept
{
public:
	TRefCountPtr<FRDGPooledBuffer> Drawn;
};

USMSchoolComponent::USMSchoolComponent()
{
	Mobility = EComponentMobility::Movable;
	SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SetCanEverAffectNavigation(false);
	SetGenerateOverlapEvents(false);
	// a school is far too small and quick for the surface cache, and only the card knows where they are: it only takes light
	bAffectDynamicIndirectLighting = false;
	bAffectDistanceFieldLighting = false;
	bVisibleInRayTracing = false;
	bWorldPositionOffsetWritesVelocity = true;
}

void USMSchoolComponent::MakePool(uint16 InSpecies, int32 Capacity, int32 InExtra, int32 InLook, const TArray<int32>& InLooks)
{
	Species = InSpecies;
	Slots = Capacity;
	Extra = InExtra;
	Look = InLook;
	Looks = InLooks;
	Roster.SetNumZeroed(Capacity);
	Kept = MakeShared<FSMSchoolKept, ESPMode::ThreadSafe>();
}

void USMSchoolComponent::TakeRoster(const FSMMoment& Moment, uint32 FirstSlot)
{
	RosterEpoch = Moment.Roster->Epoch;
	FMemory::Memzero(Roster.GetData(), Roster.NumBytes());
	Largest = 0.0;
	for (const SM::FRosterRow& Row : Moment.Roster->Rows)
	{
		const int64 I = int64(Row.Slot) - FirstSlot;
		const int32 Wants = Looks.Contains(int32(Row.Variant)) ? int32(Row.Variant) : 0;
		if (Row.Species == Species && Wants == Look && Roster.IsValidIndex(I))
		{
			Roster[I] = FVector4f(Row.Scale, float(Row.Seed / 4294967296.0), Row.Variant, 0.f);
			Largest = FMath::Max(Largest, double(Row.Scale));
		}
	}
}

bool USMSchoolComponent::Ticks(const FSMMoment& Moment, FTicks& Out) const
{
	const auto IsOurs = [this](const FSMSnapshot::FPool& Pool) { return Pool.Species == Species; };
	const FSMSnapshot::FPool* B = Moment.B->Pools.FindByPredicate(IsOurs);
	if (!B)
	{
		return false;
	}
	const FSMSnapshot::FPool* A = Moment.A->Pools.FindByPredicate(IsOurs);
	const bool bA = A && A->First == B->First && A->Count == B->Count;
	Out.First = B->First;
	Out.Count = FMath::Min<int32>(B->Count, Slots);
	Out.B = Moment.B->Records.GetData() + B->At;
	Out.A = bA ? Moment.A->Records.GetData() + A->At : Out.B;
	Out.Own = FMath::Min(Extra, B->Extra);				// what the service sends of them; the rest stay 0
	Out.OwnStride = B->Extra;
	Out.OwnB = Out.Own ? Moment.B->Extras.GetData() + B->ExtraAt : nullptr;
	Out.OwnA = Out.Own && bA && A->Extra == B->Extra ? Moment.A->Extras.GetData() + A->ExtraAt : Out.OwnB;
	return true;
}

/** As the shader places it. */
bool USMSchoolComponent::Find(const FSMMoment& Moment, int32 Index, FTransform& Out, float& OutAmp) const
{
	FTicks T;
	if (!Ticks(Moment, T) || Index >= T.Count || !(Roster[Index].X > 0.f) || (T.B[Index].Flags & SM::Hidden))
	{
		return false;
	}
	const SM::FRec& B = T.B[Index];
	const bool bJump = (B.Flags & SM::Teleport) || (T.A[Index].Flags & SM::Hidden);
	const SM::FRec& A = bJump ? B : T.A[Index];
	const float Alpha = bJump ? 1.f : Moment.Alpha;
	const FQuat4f QA(A.Q[0], A.Q[1], A.Q[2], A.Q[3]);
	FQuat4f QB(B.Q[0], B.Q[1], B.Q[2], B.Q[3]);
	if ((QA | QB) < 0.f)
	{
		QB = QB * -1.f;
	}
	FQuat4f Q = QA * (1.f - Alpha) + QB * Alpha;
	Q.Normalize();
	Out = FTransform(FQuat(Q), FVector(FMath::Lerp(FVector3f(A.P[0], A.P[1], A.P[2]), FVector3f(B.P[0], B.P[1], B.P[2]), Alpha)), FVector(Roster[Index].X));
	OutAmp = FMath::Clamp((A.Amp + (B.Amp - A.Amp) * Alpha) / 255.f, 0.f, 1.f);
	return true;
}

/** A new box only when they leave the old one, or need far less of it. */
void USMSchoolComponent::KeepInside(const FTicks& T)
{
	FVector3f Low(MAX_flt), High(-MAX_flt);
	for (int32 I = 0; I < T.Count; ++I)
	{
		if (Roster[I].X > 0.f && !(T.B[I].Flags & SM::Hidden))
		{
			const FVector3f P(T.B[I].P[0], T.B[I].P[1], T.B[I].P[2]);
			Low = Low.ComponentMin(P);
			High = High.ComponentMax(P);
		}
	}
	if (Low.X > High.X)
	{
		return;
	}
	const FBoxSphereBounds Mesh = GetStaticMesh()->GetBounds();		// whichever way an animal lies, no point of it is further off than this
	const FBox Now = FBox(FVector(Low), FVector(High)).ExpandBy((Mesh.Origin.Size() + Mesh.SphereRadius) * Largest);
	const FBox Wide = Now.ExpandBy(Now.GetExtent() * 0.4 + FVector(50.0));
	if (!Room.IsValid || !Room.IsInsideOrOn(Now.Min) || !Room.IsInsideOrOn(Now.Max) || Room.GetVolume() > 4.0 * Wide.GetVolume())
	{
		Room = Wide;
		UpdateBounds();
		MarkRenderTransformDirty();
	}
}

FBoxSphereBounds USMSchoolComponent::CalcBounds(const FTransform& LocalToWorld) const
{
	return Room.IsValid ? FBoxSphereBounds(Room).TransformBy(LocalToWorld) : Super::CalcBounds(LocalToWorld);
}

void USMSchoolComponent::Describe(FInstancedStaticMeshSceneProxyDesc& Desc) const
{
	FInstanceSceneDataBuffers Buffers(/*InbInstanceDataIsGPUOnly=*/true);
	const FInstanceSceneDataBuffers::FAccessTag Tag(PointerHash(this));
	FInstanceSceneDataBuffers::FWriteView Data = Buffers.BeginWriteAccess(Tag);
	Buffers.SetPrimitiveLocalToWorld(GetRenderMatrix(), Tag);
	Data.NumInstancesGPUOnly = Slots;
	Data.NumCustomDataFloats = NumFloats + 2 * Extra;
	Data.InstanceLocalBounds.SetNum(1);
	Data.InstanceLocalBounds[0] = GetStaticMesh()->GetBounds();
	Data.Flags.bHasPerInstanceCustomData = true;
	Data.Flags.bHasPerInstanceRandom = true;
	Data.Flags.bHasPerInstanceDynamicData = true;		// where each was before: without it TSR smears every fish
	Buffers.EndWriteAccess(Tag);
	Buffers.ValidateData();

	Desc.InitializeFromStaticMeshComponent(this);
	Desc.InstanceDataSceneProxy = MakeShared<FInstanceDataSceneProxy, ESPMode::ThreadSafe>(MoveTemp(Buffers));
	Desc.bUseGpuLodSelection = true;
}

FPrimitiveSceneProxy* USMSchoolComponent::CreateSceneProxy()
{
	return Slots > 0 ? Super::CreateSceneProxy() : nullptr;
}

FPrimitiveSceneProxy* USMSchoolComponent::CreateStaticMeshSceneProxy(Nanite::FMaterialAudit& NaniteMaterials, bool bCreateNanite)
{
	if (CheckPSOPrecachingAndBoostPriority() && GetPSOPrecacheProxyCreationStrategy() == EPSOPrecacheProxyCreationStrategy::DelayUntilPSOPrecached)
	{
		return nullptr;
	}
	FInstancedStaticMeshSceneProxyDesc Desc;
	Describe(Desc);
	if (bCreateNanite)
	{
		return ::new Nanite::FSceneProxy(NaniteMaterials, Desc);
	}
	return ::new FInstancedStaticMeshSceneProxy(Desc, GetWorld()->GetFeatureLevel());
}

void USMSchoolComponent::CollectPSOPrecacheData(const FPSOPrecacheParams& Params, FMaterialInterfacePSOPrecacheParamsList& Out)
{
	FInstancedStaticMeshComponentHelper::CollectPSOPrecacheData(*this, Params, Out);
}

void USMSchoolComponent::Pose(const FSMMoment& Moment, bool bSnap)
{
	FTicks T;
	if (!GetStaticMesh() || !Ticks(Moment, T))
	{
		return;
	}
	if (RosterEpoch != Moment.Roster->Epoch)
	{
		TakeRoster(Moment, T.First);
	}
	KeepInside(T);
	if (!SceneProxy || IsRenderStateDirty())
	{
		return;
	}

	// who was put elsewhere in any tick since the last frame: a slower picture would step over it
	TArray<uint32> Cuts;
	Cuts.SetNumZeroed(FMath::DivideAndRoundUp(Slots, 32));
	for (const FSMSnapshotPtr& Snap : Moment.Passed)
	{
		const FSMSnapshot::FPool* Pool = Snap->Pools.FindByPredicate([this](const FSMSnapshot::FPool& P) { return P.Species == Species; });
		if (Pool && Pool->First == T.First && int32(Pool->Count) >= T.Count)
		{
			const SM::FRec* Records = Snap->Records.GetData() + Pool->At;
			for (int32 I = 0; I < T.Count; ++I)
			{
				Cuts[I >> 5] |= uint32((Records[I].Flags & SM::Teleport) != 0) << (I & 31);
			}
		}
	}

	FPrimitiveSceneDesc Scene;
	Scene.SceneProxy = SceneProxy;
	GetScene()->UpdatePrimitiveInstancesFromCompute(&Scene, FGPUSceneWriteDelegate::CreateLambda(
		[T, A = Moment.A, B = Moment.B, Alpha = Moment.Alpha, bSnap, Kept = Kept, Roster = Roster, Cuts = MoveTemp(Cuts), Slots = Slots, KeptStride = 4 + FMath::DivideAndRoundUp(Extra, 4)]
		(FRDGBuilder& Graph, const FGPUSceneWriteDelegateParams& Params)
	{
		const auto Buffer = [&Graph](const TCHAR* Name, uint32 Stride, const void* Data, uint32 Bytes) -> FRDGBufferSRVRef
		{
			if (!Bytes)
			{
				return Graph.CreateSRV(GSystemTextures.GetDefaultStructuredBuffer(Graph, Stride));
			}
			const uint32 Num = FMath::DivideAndRoundUp(Bytes, Stride);
			void* Copy = Graph.Alloc(Num * Stride, 16);
			FMemory::Memcpy(Copy, Data, Bytes);
			FMemory::Memzero(static_cast<uint8*>(Copy) + Bytes, Num * Stride - Bytes);
			return Graph.CreateSRV(CreateStructuredBuffer(Graph, Name, Stride, Num, Copy, Num * Stride, ERDGInitialDataFlags::NoCopy));
		};
		const bool bNew = !Kept->Drawn.IsValid();
		FRDGBufferRef Drawn = bNew ? Graph.CreateBuffer(FRDGBufferDesc::CreateStructuredDesc(sizeof(FVector4f), Slots * KeptStride), TEXT("SMSchool.Drawn"))
			: Graph.RegisterExternalBuffer(Kept->Drawn);
		if (bNew)
		{
			AddClearUAVPass(Graph, Graph.CreateUAV(Drawn), 0u);
			Kept->Drawn = Graph.ConvertToExternalBuffer(Drawn);
		}
		const uint32 Records = T.Count * sizeof(SM::FRec), Numbers = T.Own ? T.Count * T.OwnStride : 0;
		FSMSchoolPlaceCS::FParameters* P = Graph.AllocParameters<FSMSchoolPlaceCS::FParameters>();
		P->RecsB = Buffer(TEXT("SMSchool.B"), sizeof(SM::FRec), T.B, Records);
		P->RecsA = T.A == T.B ? P->RecsB : Buffer(TEXT("SMSchool.A"), sizeof(SM::FRec), T.A, Records);
		P->OwnB = Buffer(TEXT("SMSchool.OwnB"), sizeof(uint32), T.OwnB, Numbers);
		P->OwnA = T.OwnA == T.OwnB ? P->OwnB : Buffer(TEXT("SMSchool.OwnA"), sizeof(uint32), T.OwnA, Numbers);
		P->Roster = Buffer(TEXT("SMSchool.Roster"), sizeof(FVector4f), Roster.GetData(), Roster.NumBytes());
		P->Cuts = Buffer(TEXT("SMSchool.Cuts"), sizeof(uint32), Cuts.GetData(), Cuts.NumBytes());
		P->Kept = Graph.CreateUAV(Drawn);
		P->Alpha = Alpha;
		P->Snap = bSnap || bNew;
		P->Slots = Slots;
		P->Count = T.Count;
		P->Own = T.Own;
		P->OwnStride = T.OwnStride;
		P->KeptStride = KeptStride;
		P->PrimitiveId = Params.PersistentPrimitiveId;
		P->InstanceOffset = Params.InstanceSceneDataOffset;
		P->CustomFloats = Params.NumCustomDataFloats;
		P->PayloadFlags = Params.PackedInstanceSceneDataFlags;
		PRAGMA_DISABLE_DEPRECATION_WARNINGS
		P->Writer = Params.GPUWriteParams;
		PRAGMA_ENABLE_DEPRECATION_WARNINGS
		FComputeShaderUtils::AddPass(Graph, RDG_EVENT_NAME("SMSchool"), ERDGPassFlags::Compute | ERDGPassFlags::NeverCull,
			TShaderMapRef<FSMSchoolPlaceCS>(GetGlobalShaderMap(GMaxRHIFeatureLevel)), P, FIntVector(FMath::DivideAndRoundUp(Slots, 64), 1, 1));
	}));
}
