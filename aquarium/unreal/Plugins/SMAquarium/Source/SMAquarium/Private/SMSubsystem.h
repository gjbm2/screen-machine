#pragma once

#include "SMControlLink.h"
#include "SMParams.h"
#include "SMStateLink.h"
#include "SMView.h"
#include "Subsystems/WorldSubsystem.h"
#include "SMSubsystem.generated.h"

class USMSchoolComponent;
class USMTimeStep;

/** The aquarium inside Unreal (docs/AQUARIUM.md): takes the service's world and draws the windows it asks for. Exists
 *  only in a game started with -SMLink, and begins once the level is running. */
UCLASS()
class USMSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	/** The one that is linked, if any. */
	static USMSubsystem* Get() { return Active; }
	static bool IsAskedFor(FIPv4Endpoint* OutService = nullptr);

	// for the time step
	double GetRate() const;
	/** The service's clock as drawn, seconds. */
	double GetWorldTime() const { return WorldTime; }
	/** A place in the encoder for every view that somebody watches. False when no view will be drawn. */
	bool TakePlaces(double WaitMs);

	// for the viewport client
	TArray<FSMView*> GetViewsToDraw();
	const TOptional<float>& GetExposureBias() const { return Params.ExposureBias; }
	void Submit(FSMView& View);

	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual bool DoesSupportWorldType(const EWorldType::Type Type) const override { return Type == EWorldType::Game; }
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	static void AddReferencedObjects(UObject* This, FReferenceCollector& Collector);

private:
	using FRequest = TSharedPtr<FJsonObject>;

	void Begin();
	void Handle(const FRequest& Request);
	/** Each returns the reason it could not, or nothing. */
	FString MakeSpecies(const FJsonObject& Request);
	FString OpenView(const FRequest& Request, bool& bOutLater);
	FString Set(const FJsonObject& Request);
	FString SetCvar(const FJsonObject& Request);
	TSharedPtr<FJsonObject> Stats() const;
	void CloseView(int32 Index);
	void AnswerWaiting();
	void TakeShot(FSMView& View, const FString& Path, const TSharedPtr<FJsonValue>& Id);
	void MoveWorld();
	void Quit(const FString& Why);
	bool WillDraw(const FSMView& View) const;

	static inline USMSubsystem* Active = nullptr;

	FIPv4Endpoint Service;
	TUniquePtr<FSMStateLink> State;
	TUniquePtr<FSMControlLink> Control;
	int32 ControlSession = 0;
	FSMParams Params;

	UPROPERTY()
	TObjectPtr<USMTimeStep> TimeStep;
	UPROPERTY()
	TObjectPtr<AActor> Animals;
	UPROPERTY()
	TArray<TObjectPtr<USMSchoolComponent>> Schools;
	FString SpeciesNow;		// the list they were made from
	int32 BoatSpecies = -1;	// the one that floats: it makes waves (SMWake.h)

	TMap<int32, TUniquePtr<FSMView>> Views;
	TMap<int32, uint32> Epochs;
	struct FShot
	{
		int32 View;
		FString Path;
		TSharedPtr<FJsonValue> Id;
	};
	TArray<FShot> Shots;
	TArray<TPair<int32, TSharedPtr<FJsonValue>>> Opening;	// views whose encoder is still on its way

	// the world's clock as drawn
	double WorldTime = 0.0;
	double LastTick = -1.0;
	double LastPosed = -1.0;
	int32 StateSession = 0;

	// the last second's frames
	double RateFrom = 0.0;
	int32 RateFrames = 0;
	double DrawnRate = 0.0;

	double QuitAt = 0.0;

	// another scene in this engine (op "map"): the level to open, and when. LoadMap then ends this world, and with it this
	// object, its links, views and encoders (Deinitialize); the next world's object begins as this one did at the start
	FString TravelTo;
	double TravelAt = 0.0;
	static inline int32 Maps = 0;		// levels begun in this process
};
