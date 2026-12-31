#include "SMParams.h"

#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/SkyLightComponent.h"
#include "Dom/JsonValue.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/PostProcessVolume.h"
#include "Engine/SkyLight.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "SMProtocol.h"

// UExponentialHeightFogComponent's density is 1/1000 of extinction a centimetre, and the volumetric fog halves it
static constexpr float FogDensityPerSigma = 20.f;		// sigma: 1/m

template <typename ActorType>
static ActorType* First(UWorld* World)
{
	TActorIterator<ActorType> It(World);
	return It ? *It : nullptr;
}

void FSMParams::Init(UWorld* InWorld)
{
	World = InWorld;
	Collection = LoadObject<UMaterialParameterCollection>(nullptr, TEXT("/Game/Aquarium/MPC_Aquarium"), nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!Collection.IsValid())
	{
		UE_LOG(LogSMAquarium, Error, TEXT("no material collection /Game/Aquarium/MPC_Aquarium: no surge, and mpc.* cannot be set"));
		return;
	}
	const TArray<FName> Vectors = Collection->GetVectorParameterNames();
	bHasSurge = Vectors.Contains(TEXT("Surge0")) && Vectors.Contains(TEXT("Surge1"));
	bHasDrift = Vectors.Contains(TEXT("Drift"));
	if (!bHasSurge)
	{
		UE_LOG(LogSMAquarium, Error, TEXT("MPC_Aquarium has no vectors Surge0 and Surge1: nothing will sway"));
	}
	const ADirectionalLight* Sun = First<ADirectionalLight>(World.Get());
	const ASkyLight* Sky = First<ASkyLight>(World.Get());
	bHasLight = Sun && Sky && Vectors.Contains(TEXT("Sun")) && Vectors.Contains(TEXT("Sky"));
	bHasSunColour = bHasLight && Vectors.Contains(TEXT("SunColor"));		// maps published before Dec 2026 lack it
	if (bHasLight)
	{
		ClearSun = FMath::Max(Sun->GetLightComponent()->Intensity, UE_SMALL_NUMBER);
		ClearSky = FMath::Max(Sky->GetLightComponent()->Intensity, UE_SMALL_NUMBER);
	}
}

void FSMParams::WriteLight()
{
	const ADirectionalLight* Sun = bHasLight ? First<ADirectionalLight>(World.Get()) : nullptr;
	const ASkyLight* Sky = bHasLight ? First<ASkyLight>(World.Get()) : nullptr;
	if (Sun && Sky && Collection.IsValid())
	{
		const FVector To = -Sun->GetLightComponent()->GetDirection();
		FLinearColor Colour = Sky->GetLightComponent()->GetLightColor() * FLinearColor(WaterColour.X, WaterColour.Y, WaterColour.Z);
		Colour.A = Sky->GetLightComponent()->Intensity / ClearSky;
		UMaterialParameterCollectionInstance* Mpc = World->GetParameterCollectionInstance(Collection.Get());
		Mpc->SetVectorParameterValue(TEXT("Sun"), FLinearColor(To.X, To.Y, To.Z, Sun->GetLightComponent()->Intensity / ClearSun));
		Mpc->SetVectorParameterValue(TEXT("Sky"), Colour);
		if (bHasSunColour)
		{
			FLinearColor SunColour = Sun->GetLightComponent()->GetLightColor();
			SunColour.A = 1.f;
			Mpc->SetVectorParameterValue(TEXT("SunColor"), SunColour);
		}
	}
}

bool FSMParams::Access(const FString& Path, FVector4f& V, bool bWrite, int32& OutSize, FString& OutError)
{
	UWorld* W = World.Get();
	const FLinearColor Colour(V.X, V.Y, V.Z);
	OutSize = 1;

	if (Path.StartsWith(TEXT("mpc.")) || Path.StartsWith(TEXT("mpc:")))
	{
		// mpc.Name: the shared collection. mpc:View.Name: that view's own, /Game/Aquarium/View/MPC_View
		UMaterialParameterCollection* Of = Collection.Get();
		FString Rest = Path.RightChop(4), Label = TEXT("MPC_Aquarium");
		if (Path[3] == TEXT(':'))
		{
			FString View;
			if (!Rest.Split(TEXT("."), &View, &Rest) || View.IsEmpty() || Rest.IsEmpty()
				|| View.FindLastCharByPredicate([](TCHAR C) { return !FChar::IsAlnum(C) && C != TEXT('_'); }) != INDEX_NONE)
			{
				OutError = FString::Printf(TEXT("'%s' is not mpc:View.Name"), *Path);
				return false;
			}
			Label = TEXT("MPC_") + View;
			TWeakObjectPtr<UMaterialParameterCollection>& Held = Own.FindOrAdd(View);
			if (!Held.IsValid())
			{
				Held = LoadObject<UMaterialParameterCollection>(nullptr, *FString::Printf(TEXT("/Game/Aquarium/%s/%s"), *View, *Label), nullptr, LOAD_NoWarn | LOAD_Quiet);
			}
			Of = Held.Get();
		}
		UMaterialParameterCollectionInstance* Mpc = Of ? W->GetParameterCollectionInstance(Of) : nullptr;
		const FName Name(*Rest);
		if (Mpc && Of->GetScalarParameterNames().Contains(Name))
		{
			return bWrite ? Mpc->SetScalarParameterValue(Name, V.X) : Mpc->GetScalarParameterValue(Name, V.X);
		}
		if (Mpc && Of->GetVectorParameterNames().Contains(Name))
		{
			OutSize = 4;
			if (bWrite)
			{
				return Mpc->SetVectorParameterValue(Name, FLinearColor(V.X, V.Y, V.Z, V.W));
			}
			FLinearColor Is;
			Mpc->GetVectorParameterValue(Name, Is);
			V = FVector4f(Is.R, Is.G, Is.B, Is.A);
			return true;
		}
		OutError = Mpc ? FString::Printf(TEXT("%s has no parameter '%s'"), *Label, *Name.ToString()) : FString::Printf(TEXT("the project has no %s"), *Label);
		return false;
	}

	if (Path.StartsWith(TEXT("sun.")))
	{
		ADirectionalLight* Actor = First<ADirectionalLight>(W);
		UDirectionalLightComponent* Sun = Actor ? Cast<UDirectionalLightComponent>(Actor->GetLightComponent()) : nullptr;
		if (!Sun)
		{
			OutError = TEXT("the level has no directional light");
			return false;
		}
		if (Path == TEXT("sun.intensity"))
		{
			bWrite ? Sun->SetIntensity(V.X) : void(V.X = Sun->Intensity);
			return true;
		}
		if (Path == TEXT("sun.shafts"))		// how strongly the water shows its beams, against what it does on the reef
		{
			bWrite ? Sun->SetVolumetricScatteringIntensity(V.X) : void(V.X = Sun->VolumetricScatteringIntensity);
			return true;
		}
		OutSize = 3;
		if (Path == TEXT("sun.color"))
		{
			const FLinearColor Is = Sun->GetLightColor();
			bWrite ? Sun->SetLightColor(Colour, true) : void(V = FVector4f(Is.R, Is.G, Is.B, 0.f));
			return true;
		}
		if (Path == TEXT("sun.dir"))	// world frame, towards the sun
		{
			if (bWrite)
			{
				Sun->SetWorldRotation((-SM::ToUnreal(FVector(V.X, V.Y, V.Z))).Rotation());
			}
			else
			{
				const FVector To = -Sun->GetDirection();
				V = FVector4f(To.Y, To.Z, -To.X, 0.f);
			}
			return true;
		}
	}
	else if (Path.StartsWith(TEXT("sky.")))
	{
		ASkyLight* Actor = First<ASkyLight>(W);
		if (!Actor)
		{
			OutError = TEXT("the level has no sky light");
			return false;
		}
		USkyLightComponent* Sky = Actor->GetLightComponent();
		if (Path == TEXT("sky.intensity"))
		{
			bWrite ? Sky->SetIntensity(V.X) : void(V.X = Sky->Intensity);
			return true;
		}
		if (Path == TEXT("sky.color"))		// on top of the cubemap's own colours; the water's veil takes it too (WriteLight)
		{
			OutSize = 3;
			const FLinearColor Is = Sky->GetLightColor();
			bWrite ? Sky->SetLightColor(Colour) : void(V = FVector4f(Is.R, Is.G, Is.B, 0.f));
			return true;
		}
	}
	else if (Path == TEXT("water.color"))	// the water's own light against the sky light's on the reef: only in the collection's Sky
	{
		OutSize = 3;
		bWrite ? void(WaterColour = V) : void(V = WaterColour);
		return true;
	}
	else if (Path.StartsWith(TEXT("fog.")))
	{
		AExponentialHeightFog* Actor = First<AExponentialHeightFog>(W);
		if (!Actor)
		{
			OutError = TEXT("the level has no height fog");
			return false;
		}
		UExponentialHeightFogComponent* Fog = Actor->GetComponent();
		if (Path == TEXT("fog.sigma"))		// extinction, 1/m
		{
			const float PerSigma = FogDensityPerSigma / FMath::Max(Fog->VolumetricFogExtinctionScale, 0.01f);
			bWrite ? Fog->SetFogDensity(V.X * PerSigma) : void(V.X = Fog->FogDensity / PerSigma);
			return true;
		}
		if (Path == TEXT("fog.g"))
		{
			bWrite ? Fog->SetVolumetricFogScatteringDistribution(V.X) : void(V.X = Fog->VolumetricFogScatteringDistribution);
			return true;
		}
		if (Path == TEXT("fog.albedo"))		// linear
		{
			OutSize = 3;
			const FLinearColor Is(Fog->VolumetricFogAlbedo);
			bWrite ? Fog->SetVolumetricFogAlbedo(Colour.ToFColorSRGB()) : void(V = FVector4f(Is.R, Is.G, Is.B, 0.f));
			return true;
		}
	}
	else if (Path == TEXT("exposure.bias"))
	{
		if (bWrite)
		{
			ExposureBias = V.X;
		}
		else
		{
			const APostProcessVolume* Volume = First<APostProcessVolume>(W);
			V.X = ExposureBias.IsSet() ? *ExposureBias : Volume ? Volume->Settings.AutoExposureBias : 0.f;
		}
		return true;
	}
	OutError = FString::Printf(TEXT("no such path '%s'"), *Path);
	return false;
}

bool FSMParams::Get(const FString& Path, TSharedPtr<FJsonValue>& OutValue, FString& OutError)
{
	FVector4f V(0.f, 0.f, 0.f, 0.f);
	int32 Size = 0;
	if (!Access(Path, V, false, Size, OutError))
	{
		return false;
	}
	if (Size == 1)
	{
		OutValue = MakeShared<FJsonValueNumber>(V.X);
		return true;
	}
	TArray<TSharedPtr<FJsonValue>> List;
	for (int32 I = 0; I < Size; ++I)
	{
		List.Add(MakeShared<FJsonValueNumber>(V[I]));
	}
	OutValue = MakeShared<FJsonValueArray>(List);
	return true;
}

bool FSMParams::Set(const FString& Path, const FJsonValue& Value, float RampSeconds, FString& OutError)
{
	FRamp Ramp = {FVector4f(0.f, 0.f, 0.f, 0.f), FVector4f(0.f, 0.f, 0.f, 0.f), 0.f, RampSeconds};
	int32 Size = 0;
	if (!Access(Path, Ramp.From, false, Size, OutError))
	{
		return false;
	}
	double Number = 0.0;
	const TArray<TSharedPtr<FJsonValue>>* List = nullptr;
	int32 Given = 0;
	if (Value.TryGetNumber(Number))
	{
		Ramp.To.X = float(Number);
		Given = 1;
	}
	else if (Value.TryGetArray(List) && List->Num() <= 4)
	{
		for (const TSharedPtr<FJsonValue>& Item : *List)
		{
			if (!Item->TryGetNumber(Number))
			{
				Given = -1;
				break;
			}
			Ramp.To[Given++] = float(Number);
		}
	}
	if (Given != Size && !(Size == 4 && Given == 3))
	{
		OutError = FString::Printf(TEXT("'%s' takes %d number(s)"), *Path, Size);
		return false;
	}
	if (Path == TEXT("sun.dir"))
	{
		Ramp.To = Ramp.To.GetSafeNormal();	// so that a ramp swings evenly
	}
	Ramps.Remove(Path);
	if (RampSeconds > 0.f)
	{
		Ramps.Add(Path, Ramp);
		return true;
	}
	return Access(Path, Ramp.To, true, Size, OutError);
}

void FSMParams::Tick(float DeltaSeconds)
{
	for (auto It = Ramps.CreateIterator(); It; ++It)
	{
		FRamp& Ramp = It.Value();
		Ramp.At = FMath::Min(Ramp.At + DeltaSeconds / Ramp.Seconds, 1.f);
		FVector4f V = Ramp.From + (Ramp.To - Ramp.From) * Ramp.At;
		int32 Size = 0;
		FString Error;
		if (!Access(It.Key(), V, true, Size, Error) || Ramp.At >= 1.f)
		{
			It.RemoveCurrent();
		}
	}
	WriteLight();
}

void FSMParams::SetWater(const FLinearColor& Surge0, const FLinearColor& Surge1, double Seconds, double Dt)
{
	if (bHasSurge && World.IsValid() && Collection.IsValid())
	{
		UMaterialParameterCollectionInstance* Mpc = World->GetParameterCollectionInstance(Collection.Get());
		Mpc->SetVectorParameterValue(TEXT("Surge0"), Surge0);
		Mpc->SetVectorParameterValue(TEXT("Surge1"), Surge1);
		// the waves repeat every 600 s (LOOP_S in aq_waves.py) and one layer runs at 0.6 of the clock: 3000 s is whole for both.
		// A float that only grew would come to move in steps
		Mpc->SetVectorParameterValue(TEXT("Water"), FLinearColor(float(FMath::Fmod(Seconds, 3000.0)), 1.f, 0.f, 0.f));
		if (bHasDrift)
		{
			// summed here, not current x time in the shader: the current changes, and hours of time would multiply every change
			constexpr double Box = 400.0;		// cm, SNOW_BOX in aq_materials.py
			const FVector2D Was = Drift;
			Drift += FVector2D(Surge1.B, Surge1.A) * Dt;
			const FVector2D Turns(FMath::Floor(Drift.X / Box) * Box, FMath::Floor(Drift.Y / Box) * Box);
			Drift -= Turns;
			Mpc->SetVectorParameterValue(TEXT("Drift"), FLinearColor(Drift.X, Drift.Y, Was.X - Turns.X, Was.Y - Turns.Y));
		}
	}
}

void FSMParams::SetFogStart(float Centimetres)
{
	if (AExponentialHeightFog* Actor = First<AExponentialHeightFog>(World.Get()))
	{
		Actor->GetComponent()->SetStartDistance(Centimetres);
		Actor->GetComponent()->SetVolumetricFogStartDistance(Centimetres);
	}
}
