#pragma once

#include "CoreMinimal.h"

class FJsonValue;
class UMaterialParameterCollection;

/** The named controls of the scene (control op "set", docs/AQUARIUM.md section 3). Every value is up to four floats and
 *  can take a while to get where it is told to go. */
class FSMParams
{
public:
	void Init(UWorld* InWorld);

	/** False with the reason when there is no such path, the value has the wrong shape, or the thing is not in the level. */
	bool Set(const FString& Path, const FJsonValue& Value, float RampSeconds, FString& OutError);

	/** What a control is now: a number, or a list of three or four. */
	bool Get(const FString& Path, TSharedPtr<FJsonValue>& OutValue, FString& OutError);

	void Tick(float DeltaSeconds);

	/** Surge0 and Surge1 of the collection in Unreal axes and centimetres, and the clock that the waves run by. */
	/** Dt: world seconds since the frame before, 0 after a jump. */
	void SetWater(const FLinearColor& Surge0, const FLinearColor& Surge1, double Seconds, double Dt);

	/** Water begins at the glass. */
	void SetFogStart(float Centimetres);

	TOptional<float> ExposureBias;	// each view applies it

private:
	/** Reads (bWrite false) or writes one control. */
	bool Access(const FString& Path, FVector4f& Value, bool bWrite, int32& OutSize, FString& OutError);

	/** Sun, SunColor and Sky of the collection, for the materials that draw light themselves (veil, shafts, caustics, surface). */
	void WriteLight();

	struct FRamp
	{
		FVector4f From, To;
		float At, Seconds;
	};
	TMap<FString, FRamp> Ramps;
	TWeakObjectPtr<UWorld> World;
	TWeakObjectPtr<UMaterialParameterCollection> Collection;
	TMap<FString, TWeakObjectPtr<UMaterialParameterCollection>> Own;		// a view's own, by the view's name: mpc:View.Name
	bool bHasSurge = false;
	bool bHasDrift = false;
	FVector2D Drift = FVector2D::ZeroVector;		// cm, how far the current has carried the specks
	bool bHasLight = false;
	bool bHasSunColour = false;
	FVector4f WaterColour = FVector4f(1.f, 1.f, 1.f, 0.f);		// times the sky light's colour, in Sky
	float ClearSun = 0.f, ClearSky = 0.f;	// intensities of the scene as built: level 1
};
