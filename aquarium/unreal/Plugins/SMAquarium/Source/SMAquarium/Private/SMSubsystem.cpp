#include "SMSubsystem.h"

#include "Async/Async.h"
#include "DynamicRHI.h"
#include "Dom/JsonObject.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureRenderTarget2D.h"
#include "EngineUtils.h"
#include "GameFramework/Pawn.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformFileManager.h"
#include "ImageUtils.h"
#include "Materials/MaterialInterface.h"
#include "Misc/Base64.h"
#include "Misc/CommandLine.h"
#include "Misc/Compression.h"
#include "Misc/PackageName.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Policies/CondensedJsonPrintPolicy.h"
#include "RenderTimer.h"
#include "Serialization/JsonSerializer.h"
#include "SMMemory.h"
#include "SMPointsTexture.h"
#include "SMSchool.h"
#include "SMTimeStep.h"
#include "SMWake.h"
#include "SMViewportClient.h"
#include "TextureResource.h"

static constexpr double DrawBehind = 0.150;		// s: how old the world is when drawn, so that a late tick never shows
static constexpr double AloneSeconds = 30.0;	// with nobody to draw for, leave the GPU to others
static constexpr int64 MaxPixels = 4096 * 2304;	// a larger window by mistake would hold up the whole machine
static constexpr int32 ShotFrames = 60;			// what the temporal upscaler and Lumen need to settle

bool USMSubsystem::IsAskedFor(FIPv4Endpoint* OutService)
{
	FString Text;
	if (!FParse::Value(FCommandLine::Get(), TEXT("SMLink="), Text))
	{
		return false;
	}
	FIPv4Endpoint Parsed;
	const bool bGood = FIPv4Endpoint::Parse(Text, Parsed);
	if (!bGood)
	{
		UE_LOG(LogSMAquarium, Error, TEXT("-SMLink=%s is not an address and port"), *Text);
	}
	else if (OutService)
	{
		*OutService = Parsed;
	}
	return bGood;
}

bool USMSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	return Super::ShouldCreateSubsystem(Outer) && !GIsEditor && IsAskedFor();
}

TStatId USMSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(USMSubsystem, STATGROUP_Tickables);
}

void USMSubsystem::AddReferencedObjects(UObject* This, FReferenceCollector& Collector)
{
	Super::AddReferencedObjects(This, Collector);
	for (const auto& [Index, View] : CastChecked<USMSubsystem>(This)->Views)
	{
		if (FSceneViewStateInterface* Memory = View->State.GetReference())
		{
			Memory->AddReferencedObjects(Collector);		// materials the renderer's history still uses
		}
	}
}

void USMSubsystem::Begin()
{
	IsAskedFor(&Service);
	Active = this;
	++Maps;
	UE_LOG(LogSMAquarium, Display, TEXT("level %d of this engine: %s, %.0f MB on the card"), Maps, *GetWorld()->GetOutermost()->GetName(),
		SMVideoMemoryMb());
	Params.Init(GetWorld());
	// the player's own body has no place in the reef
	for (TActorIterator<APawn> It(GetWorld()); It; ++It)
	{
		It->Destroy();
	}
	Control = MakeUnique<FSMControlLink>(Service);
	if (GetWorld()->GetFeatureLevel() < ERHIFeatureLevel::SM6)
	{
		// Lumen, Nanite and virtual shadow maps are silently off below it, and the picture merely looks poor
		Quit(TEXT("not running at shader model 6: check D3D12TargetedShaderFormats and the GPU driver"));
		return;
	}
	if (!Cast<USMViewportClient>(GetWorld()->GetGameViewport()))
	{
		Quit(TEXT("the engine did not take USMViewportClient: nothing would be drawn"));
		return;
	}
	TimeStep = NewObject<USMTimeStep>(GEngine);
	GEngine->SetCustomTimeStep(TimeStep);
	State = MakeUnique<FSMStateLink>(Service);
}

void USMSubsystem::Deinitialize()
{
	if (Active == this)
	{
		Active = nullptr;
		if (TimeStep && GEngine->GetCustomTimeStep() == TimeStep)
		{
			GEngine->SetCustomTimeStep(nullptr);
		}
		Views.Empty();
		FlushRenderingCommands();
		if (!FSMEncoder::WaitForAll(5.0))
		{
			SMDie(TEXT("a video encoder did not close"));
		}
		State.Reset();
		Control.Reset();
	}
	Super::Deinitialize();
}

void USMSubsystem::Quit(const FString& Why)
{
	Control->Tell(Why);
	QuitAt = FPlatformTime::Seconds() + 1.0;		// time for the line to go out
}

void USMSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	if (!Control)
	{
		if (Active || !GetWorld()->HasBegunPlay())
		{
			return;
		}
		Begin();
	}
	const double Now = FPlatformTime::Seconds();
	if (QuitAt > 0.0)
	{
		if (Now > QuitAt)
		{
			QuitAt = Now + 1e6;
			UE_LOG(LogSMAquarium, Display, TEXT("leaving"));
			// nothing here needs saving, and the service gives an engine six seconds to go
			Async(EAsyncExecution::Thread, [] { FPlatformProcess::Sleep(4.f); FPlatformMisc::RequestExitWithStatus(true, 0); });
			FPlatformMisc::RequestExit(false);
		}
		return;
	}
	if (TravelAt > 0.0 && Now > TravelAt)
	{
		TravelAt = 0.0;
		UE_LOG(LogSMAquarium, Display, TEXT("opening %s in this engine, %.0f MB on the card"), *TravelTo, SMVideoMemoryMb());
		// taken up by the engine's next tick (UGameEngine::Tick -> TickWorldTravel -> Browse -> LoadMap). "quiet": no
		// loading frame is drawn in between; nobody would see it
		GEngine->SetClientTravel(GetWorld(), *(TravelTo + TEXT("?quiet")), TRAVEL_Absolute);
		return;
	}
	if (Control->SecondsAlone() > AloneSeconds)
	{
		UE_LOG(LogSMAquarium, Warning, TEXT("the service has been gone for %.0f s"), AloneSeconds);
		QuitAt = Now;
		return;
	}
	if (ControlSession != Control->GetSession() || !Control->IsConnected())
	{
		ControlSession = Control->GetSession();
		Views.Empty();
		Shots.Empty();
		Opening.Empty();
	}
	while (const FRequest Request = Control->Next())
	{
		Handle(Request);
	}
	AnswerWaiting();
	Params.Tick(DeltaTime);
	MoveWorld();
	if (Now - RateFrom >= 1.0)
	{
		DrawnRate = RateFrames / (Now - RateFrom);
		RateFrom = Now;
		RateFrames = 0;
	}
}

// ---------------------------------------------------------------- the world

void USMSubsystem::MoveWorld()
{
	double LocalAtZero = 0.0;
	int32 Session = 0;
	if (!State || !State->GetClock(LocalAtZero, Session))
	{
		return;
	}
	const double Before = WorldTime;
	const double Target = TimeStep->GetFrameTime() - LocalAtZero - DrawBehind;
	WorldTime += FApp::GetDeltaTime();
	const double Error = Target - WorldTime;
	bool bSnap = false;
	if (Session != StateSession || FMath::Abs(Error) > 0.25)
	{
		StateSession = Session;
		WorldTime = Target;
		LastTick = -1.0;
		bSnap = true;
	}
	else
	{
		WorldTime += FMath::Clamp(Error * 0.02, -0.0005, 0.0005);	// follow the service's clock without a jolt
	}

	FSMMoment Moment;
	bool bWatched = false;
	for (const auto& [Index, View] : Views)
	{
		bWatched |= View->Encoder->HoldsPlace();
	}
	if (!bWatched || !State->GetMoment(WorldTime, LastTick, Moment) || !Moment.Roster)
	{
		return;
	}
	bSnap |= WorldTime - LastPosed > 0.25;
	for (USMPoolComponent* School : Schools)
	{
		School->Pose(Moment, bSnap);
		FTransform At;
		float Engine = 0.f;
		if (School->Species == BoatSpecies)
		{
			const bool bHere = School->Find(Moment, 0, At, Engine);
			const SMWake::FBoat Boat{FVector2f(float(At.GetTranslation().X), float(At.GetTranslation().Y)) / 100.f,
				float(FMath::DegreesToRadians(At.Rotator().Yaw)), Engine * 12.f};
			SMWake::SetBoat(bHere ? &Boat : nullptr);
		}
	}
	SMPoints::Pose(State->GetShapes(), Moment, bSnap);
	LastTick = Moment.B->Time;
	LastPosed = WorldTime;

	// world x and z are Unreal's Y and -X
	const SM::FSurge& Surge = Moment.B->Surge;
	const double Phase = FMath::Fmod(Moment.SurgePhase(WorldTime), UE_DOUBLE_TWO_PI);
	const double Past = Phase - (bSnap ? 0.0 : Surge.Omega * (WorldTime - Before));
	Params.SetWater(FLinearColor(-Surge.DirZ, Surge.DirX, Surge.Amplitude * 100.f, Surge.Wavenumber / 100.f),
		FLinearColor(float(Phase), float(Past), -Surge.CurrentZ * 100.f, Surge.CurrentX * 100.f), WorldTime, bSnap ? 0.0 : WorldTime - Before);
}

// ---------------------------------------------------------------- the views

double USMSubsystem::GetRate() const
{
	int32 Rate = 0;
	for (const auto& [Index, View] : Views)
	{
		Rate = FMath::Max(Rate, View->Format.Fps);
	}
	return Rate > 0 ? Rate : 60.0;
}

bool USMSubsystem::WillDraw(const FSMView& View) const
{
	const auto IsOfView = [&View](const FShot& Shot) { return Shot.View == View.Format.View; };
	return View.Encoder->GetState() == FSMEncoder::EState::Ready && (View.Encoder->GetLink().IsConnected() || Shots.ContainsByPredicate(IsOfView));
}

bool USMSubsystem::TakePlaces(double WaitMs)
{
	const double Until = FPlatformTime::Seconds() + WaitMs / 1000.0;
	bool bAny = false;
	for (const auto& [Index, View] : Views)
	{
		if (WillDraw(*View))
		{
			bAny |= View->Encoder->TakePlace(FMath::Max(0.0, (Until - FPlatformTime::Seconds()) * 1000.0));
		}
	}
	return bAny;
}

TArray<FSMView*> USMSubsystem::GetViewsToDraw()
{
	TArray<FSMView*> Ready;
	for (const auto& [Index, View] : Views)
	{
		if (View->Encoder->HoldsPlace())
		{
			Ready.Add(View.Get());
		}
	}
	return Ready;
}

void USMSubsystem::Submit(FSMView& View)
{
	View.Encoder->Submit(View.Drawn->GameThread_GetRenderTargetResource(), View.DrawnAt, TimeStep->GetFrame(), WorldTime, View.Hdr.Gain, View.Panel);
	View.bCut = false;
	++View.FramesDrawn;
	if (View.Format.View == Views.CreateConstIterator().Key())
	{
		++RateFrames;
	}
}

void USMSubsystem::CloseView(int32 Index)
{
	Views.Remove(Index);
	Shots.RemoveAll([this, Index](const FShot& Shot)
	{
		if (Shot.View == Index)
		{
			Control->Reply(Shot.Id, TEXT("the view was closed"));
		}
		return Shot.View == Index;
	});
	Opening.RemoveAll([this, Index](const auto& Wait)
	{
		if (Wait.Key == Index)
		{
			Control->Reply(Wait.Value, TEXT("the view was closed"));
		}
		return Wait.Key == Index;
	});
}

void USMSubsystem::AnswerWaiting()
{
	TArray<int32> Broken;
	for (const auto& [Index, View] : Views)
	{
		if (View->Encoder->GetState() == FSMEncoder::EState::Failed)
		{
			Broken.Add(Index);
		}
	}
	Opening.RemoveAll([this](const auto& Wait)
	{
		const FSMEncoder& Encoder = *Views[Wait.Key]->Encoder;
		if (Encoder.GetState() != FSMEncoder::EState::Opening)
		{
			Control->Reply(Wait.Value, Encoder.GetError());
			return true;
		}
		return false;
	});
	for (const int32 Index : Broken)
	{
		const TSharedPtr<FJsonObject> Which = MakeShared<FJsonObject>();
		Which->SetNumberField(TEXT("view"), Index);
		Control->Tell(FString::Printf(TEXT("view %d closed: %s"), Index, *Views[Index]->Encoder->GetError()), Which);
		CloseView(Index);
	}
	for (int32 I = Shots.Num() - 1; I >= 0; --I)
	{
		FSMView& View = *Views[Shots[I].View];
		if (View.FramesDrawn >= ShotFrames)
		{
			TakeShot(View, Shots[I].Path, Shots[I].Id);
			Shots.RemoveAt(I);
		}
	}
}

void USMSubsystem::TakeShot(FSMView& View, const FString& Path, const TSharedPtr<FJsonValue>& Id)
{
	TArray<FColor> Pixels;
	const FIntRect Where(View.DrawnAt, View.DrawnAt + FIntPoint(View.Format.Width, View.Format.Height));
	if (!View.Drawn->GameThread_GetRenderTargetResource()->ReadPixels(Pixels, FReadSurfaceDataFlags(RCM_UNorm, CubeFace_MAX), Where))
	{
		Control->Reply(Id, TEXT("could not read the picture back"));
		return;
	}
	const FIntPoint Size(View.Format.Width, View.Format.Height);
	Async(EAsyncExecution::ThreadPool, [Pixels = MoveTemp(Pixels), Size, Path, Id]() mutable
	{
		for (FColor& Pixel : Pixels)
		{
			Pixel.A = 255;
		}
		const FImageView Image(Pixels.GetData(), Size.X, Size.Y, EGammaSpace::sRGB);
		const bool bSaved = FImageUtils::SaveImageByExtension(*Path, Image);
		AsyncTask(ENamedThreads::GameThread, [bSaved, Path, Id]
		{
			if (Active)
			{
				Active->Control->Reply(Id, bSaved ? FString() : FString::Printf(TEXT("could not write %s"), *Path));
			}
		});
	});
}

// ---------------------------------------------------------------- control

static FString SetPanel(const FJsonObject& Request, FSMView& View)
{
	FString Data;
	if (!Request.TryGetStringField(TEXT("data"), Data) || Data.IsEmpty())
	{
		View.Panel.Reset();
		return FString();
	}
	const TSharedRef<FSMPanel, ESPMode::ThreadSafe> Panel = MakeShared<FSMPanel, ESPMode::ThreadSafe>();
	FIntPoint& At = Panel->At;
	FIntPoint& Size = Panel->Size;
	int32 Serial = 0;
	if (!View.Format.bHdr || !Request.TryGetNumberField(TEXT("x"), At.X) || !Request.TryGetNumberField(TEXT("y"), At.Y) || !Request.TryGetNumberField(TEXT("w"), Size.X)
		|| !Request.TryGetNumberField(TEXT("h"), Size.Y) || !Request.TryGetNumberField(TEXT("serial"), Serial) || Serial < 0 || Serial > 0x3FFF
		|| At.X < 0 || At.Y < 0 || Size.X < 4 || Size.Y < 2 || Size.X > View.Format.SentWidth - At.X || Size.Y > View.Format.SentHeight - At.Y
		|| (At.X | At.Y | Size.Y) & 1 || Size.X & 3)
	{
		return TEXT("view_panel needs an HDR view, and an even x, y, w (by 4), h inside its picture, a serial and data");
	}
	TArray<uint8> Packed;
	Panel->Serial = uint16(Serial);
	Panel->Cells.SetNumUninitialized(Size.X * Size.Y / 4);
	if (!FBase64::Decode(Data, Packed)
		|| !FCompression::UncompressMemory(NAME_Zlib, Panel->Cells.GetData(), Size.X * Size.Y, Packed.GetData(), Packed.Num()))
	{
		return TEXT("view_panel: the data is not w x h bytes, zlib in base64");
	}
	View.Panel = Panel;
	return FString();
}

void USMSubsystem::Handle(const FRequest& Request)
{
	const TSharedPtr<FJsonValue> Id = Request->TryGetField(TEXT("id"));
	const FString Op = Request->GetStringField(TEXT("op"));
	int32 Index = -1;
	const bool bHasView = Request->TryGetNumberField(TEXT("view"), Index) && Views.Contains(Index);
	const auto NoView = [Index] { return FString::Printf(TEXT("view %d is not open"), Index); };
	FString Error;
	TSharedPtr<FJsonObject> Fields;

	if (Op == TEXT("species"))
	{
		Error = MakeSpecies(*Request);
	}
	else if (Op == TEXT("view_open"))
	{
		bool bLater = false;
		Error = OpenView(Request, bLater);
		if (bLater)
		{
			return;
		}
	}
	else if (Op == TEXT("view_close"))
	{
		bHasView ? CloseView(Index) : void(Error = NoView());
	}
	else if (Op == TEXT("idr"))
	{
		bHasView ? Views[Index]->Encoder->GetLink().RequestKey() : void(Error = NoView());
	}
	else if (Op == TEXT("view_gain"))		// the room's brightness on an HDR view; an SDR view's is stream_service's own
	{
		FSMHdrLook Look = bHasView ? Views[Index]->Hdr : FSMHdrLook();
		if (!bHasView)
		{
			Error = NoView();
		}
		else if (!Views[Index]->Format.bHdr || !Request->TryGetNumberField(TEXT("gain"), Look.Gain) || !Look.IsGood())
		{
			Error = TEXT("view_gain needs an HDR view and a gain of 0 to 1");
		}
		else
		{
			Views[Index]->Hdr = Look;
		}
	}
	else if (Op == TEXT("view_panel"))		// text over an HDR view: x, y, w, h in pixels of what is sent, serial, and data (zlib in base64, SMPanel.usf's bytes). Without data: none
	{
		Error = bHasView ? SetPanel(*Request, *Views[Index]) : NoView();
	}
	else if (Op == TEXT("set"))
	{
		Error = Set(*Request);
	}
	else if (Op == TEXT("get"))
	{
		FString Path;
		TSharedPtr<FJsonValue> Value;
		if (!Request->TryGetStringField(TEXT("path"), Path))
		{
			Error = TEXT("get needs a path");
		}
		else if (Params.Get(Path, Value, Error))
		{
			Fields = MakeShared<FJsonObject>();
			Fields->SetField(TEXT("value"), Value);
		}
	}
	else if (Op == TEXT("cvar"))
	{
		Error = SetCvar(*Request);
	}
	else if (Op == TEXT("stats"))
	{
		Fields = Stats();
	}
	else if (Op == TEXT("shot"))
	{
		FString Path;
		if (!Request->TryGetStringField(TEXT("path"), Path) || !Path.EndsWith(TEXT(".png")))
		{
			Error = TEXT("shot needs a path ending in .png");
		}
		else if (!bHasView)
		{
			Error = NoView();
		}
		else
		{
			Shots.Add({Index, Path, Id});
			return;
		}
	}
	else if (Op == TEXT("quit"))
	{
		QuitAt = FPlatformTime::Seconds() + 0.2;
	}
	else if (Op == TEXT("map"))
	{
		FString Map;
		if (!Request->TryGetStringField(TEXT("map"), Map) || !Map.StartsWith(TEXT("/")))
		{
			Error = TEXT("map needs a level's package name");
		}
		else if (!FPackageName::DoesPackageExist(Map))
		{
			Error = FString::Printf(TEXT("no level %s in this project"), *Map);
		}
		else if (Map == GetWorld()->GetOutermost()->GetName())
		{
			Error = FString::Printf(TEXT("already in %s"), *Map);		// yes always means: this link ends and the next comes from there
		}
		else
		{
			TravelTo = Map;
			TravelAt = FPlatformTime::Seconds() + 0.25;		// time for the answer to go out, as with quit
		}
	}
	else
	{
		Error = FString::Printf(TEXT("no such op '%s'"), *Op);
	}
	Control->Reply(Id, Error, Fields);
}

FString USMSubsystem::MakeSpecies(const FJsonObject& Request)
{
	const TArray<TSharedPtr<FJsonValue>>* List = nullptr;
	if (!Request.TryGetArrayField(TEXT("list"), List))
	{
		return TEXT("species needs a list");
	}
	FString Asked;
	FJsonSerializer::Serialize(*List, TJsonWriterFactory<TCHAR, TCondensedJsonPrintPolicy<TCHAR>>::Create(&Asked));
	if (Asked == SpeciesNow)
	{
		return FString();
	}
	if (Animals)
	{
		Animals->Destroy();
	}
	Schools.Reset();
	BoatSpecies = -1;
	SMWake::SetBoat(nullptr);
	SpeciesNow = Asked;
	LastPosed = -1.0;
	Animals = GetWorld()->SpawnActor<AActor>();
	TArray<FString> Wrong;
	for (const TSharedPtr<FJsonValue>& Item : *List)
	{
		const TSharedPtr<FJsonObject>* Row = nullptr;
		int32 Species = -1;
		int32 Capacity = 0;
		FString Name, MeshPath;
		if (!Item->TryGetObject(Row) || !(*Row)->TryGetNumberField(TEXT("id"), Species) || !(*Row)->TryGetNumberField(TEXT("capacity"), Capacity)
			|| !(*Row)->TryGetStringField(TEXT("mesh"), MeshPath) || Species < 0 || Species > 0xFFFF || Capacity < 1)
		{
			Wrong.Add(TEXT("a species needs id, mesh and capacity"));
			continue;
		}
		(*Row)->TryGetStringField(TEXT("name"), Name);
		if (Name == TEXT("boat"))
		{
			BoatSpecies = Species;
		}
		double WpoCm = 0.0;
		(*Row)->TryGetNumberField(TEXT("wpo_cm"), WpoCm);
		int32 Extra = 0;
		(*Row)->TryGetNumberField(TEXT("extra"), Extra);
		Extra = FMath::Clamp(Extra, 0, SM::MaxExtra);
		TArray<int32> Looks;
		for (int32 V = 1; V < 8; ++V)
		{
			if (FPackageName::DoesPackageExist(FString::Printf(TEXT("%s_v%d"), *MeshPath, V)))
			{
				Looks.Add(V);
			}
		}
		TArray<int32> All = Looks;
		All.Insert(0, 0);
		for (const int32 Look : All)
		{
			const FString Path = Look ? FString::Printf(TEXT("%s_v%d"), *MeshPath, Look) : MeshPath;
			UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, *Path);
			if (!Mesh)
			{
				Wrong.Add(FString::Printf(TEXT("%s: no mesh %s"), *Name, *Path));
				continue;
			}
			for (const FStaticMaterial& Slot : Mesh->GetStaticMaterials())
			{
				// the renderer clamps to the material's own figure, and culls by it
				if (Slot.MaterialInterface && Slot.MaterialInterface->GetMaxWorldPositionOffsetDisplacement() < WpoCm)
				{
					UE_LOG(LogSMAquarium, Warning, TEXT("%s: material %s lets a vertex move %.1f cm, but the species needs %.1f"), *Name,
						*Slot.MaterialInterface->GetName(), Slot.MaterialInterface->GetMaxWorldPositionOffsetDisplacement(), WpoCm);
				}
			}
			USMPoolComponent* School = NewObject<USMPoolComponent>(Animals, FName(*FString::Printf(TEXT("School_%d_%s_%d"), Species, *Name, Look)));
			School->SetStaticMesh(Mesh);
			School->MakePool(uint16(Species), Capacity, Extra, Look, Looks);
			School->RegisterComponent();
			Schools.Add(School);
		}
	}
	UE_LOG(LogSMAquarium, Display, TEXT("%d species ready, %d meshes"), List->Num(), Schools.Num());
	return FString::Join(Wrong, TEXT("; "));
}

static bool Point(const FJsonObject& Request, const TCHAR* Field, FVector& Out)
{
	const TArray<TSharedPtr<FJsonValue>>* List = nullptr;
	return Request.TryGetArrayField(Field, List) && List->Num() == 3 && (*List)[0]->TryGetNumber(Out.X) && (*List)[1]->TryGetNumber(Out.Y)
		&& (*List)[2]->TryGetNumber(Out.Z);
}

FString USMSubsystem::OpenView(const FRequest& Request, bool& bOutLater)
{
	FSMVideoFormat Format;
	FVector Eye, LowerLeft, LowerRight, UpperLeft;
	if (!Request->TryGetNumberField(TEXT("view"), Format.View) || !Request->TryGetNumberField(TEXT("w"), Format.Width)
		|| !Request->TryGetNumberField(TEXT("h"), Format.Height) || !Point(*Request, TEXT("eye"), Eye) || !Point(*Request, TEXT("ll"), LowerLeft)
		|| !Point(*Request, TEXT("lr"), LowerRight) || !Point(*Request, TEXT("ul"), UpperLeft))
	{
		return TEXT("view_open needs view, w, h, eye, ll, lr and ul");
	}
	Request->TryGetStringField(TEXT("screen"), Format.Screen);
	Request->TryGetNumberField(TEXT("fps"), Format.Fps);
	Request->TryGetNumberField(TEXT("bitrate"), Format.Bitrate);
	Format.SentWidth = Format.Width;
	Format.SentHeight = Format.Height;
	Request->TryGetNumberField(TEXT("sent_w"), Format.SentWidth);
	Request->TryGetNumberField(TEXT("sent_h"), Format.SentHeight);
	Request->TryGetNumberField(TEXT("preset"), Format.Preset);
	double Resolution = 0.5;
	Request->TryGetNumberField(TEXT("resolution"), Resolution);
	FSMHdrLook Hdr;
	Request->TryGetBoolField(TEXT("hdr"), Format.bHdr);
	Request->TryGetNumberField(TEXT("hdr_white"), Hdr.White);
	Request->TryGetNumberField(TEXT("hdr_peak"), Hdr.Peak);
	Request->TryGetNumberField(TEXT("gain"), Hdr.Gain);
	if (Format.bHdr && !Hdr.IsGood())
	{
		return TEXT("view_open: hdr_white, hdr_peak or gain is out of range");
	}
	if (Format.SentWidth != Format.Width || Format.SentHeight != Format.Height)
	{
		if (!Format.bHdr || Format.SentWidth < Format.Width || Format.SentHeight < Format.Height || (Format.SentWidth | Format.SentHeight) & 1
			|| int64(Format.SentWidth) * Format.SentHeight > MaxPixels)
		{
			return TEXT("view_open: sent_w and sent_h are for an HDR view, even, and no smaller than w and h");
		}
	}
	Format.HdrPeak = FMath::RoundToInt32(Hdr.Peak);
	if (Format.View < 0 || Format.View > 0xFFFF || Format.Width < 64 || Format.Height < 64 || int64(Format.Width) * Format.Height > MaxPixels
		|| (Format.Width | Format.Height) & 1 || Format.Fps < 1 || Format.Fps > 240 || Format.Bitrate < 1'000'000 || Format.Bitrate > 800'000'000
		|| Resolution < 0.25 || Resolution > 2.0)
	{
		return TEXT("view_open: a size, rate, bitrate or resolution is out of range");
	}
	FSMGlass Glass;
	if (!Glass.Set(Eye, LowerLeft, LowerRight, UpperLeft))
	{
		return TEXT("view_open: the corners are not an upright rectangle in front of the eye");
	}

	const TUniquePtr<FSMView>* Open = Views.Find(Format.View);
	const bool bSame = Open && (*Open)->Format.Width == Format.Width && (*Open)->Format.Height == Format.Height
		&& (*Open)->Format.SentWidth == Format.SentWidth && (*Open)->Format.SentHeight == Format.SentHeight && (*Open)->Format.Preset == Format.Preset
		&& (*Open)->Format.Fps == Format.Fps
		&& (*Open)->Format.Bitrate == Format.Bitrate && (*Open)->Format.bHdr == Format.bHdr && (!Format.bHdr || (*Open)->Format.HdrPeak == Format.HdrPeak)
		&& (*Open)->Format.Screen == Format.Screen && (*Open)->Encoder->GetState() != FSMEncoder::EState::Failed;
	if (!bSame)
	{
		CloseView(Format.View);
		TUniquePtr<FSMView> View = MakeUnique<FSMView>();
		Format.Epoch = ++Epochs.FindOrAdd(Format.View);
		View->Format = Format;
		View->Make(GetWorld(), Service);
		Views.Add(Format.View, MoveTemp(View));
	}
	// the same window with another eye or angle goes on without a break in the video
	FSMView& View = *Views[Format.View];
	View.bCut |= FVector::Dist(View.Glass.Eye, Glass.Eye) > 50.0;
	View.Glass = Glass;
	View.Resolution = float(Resolution);
	View.Hdr = Hdr;

	float Nearest = Glass.Distance;
	for (const auto& [Index, Other] : Views)
	{
		Nearest = FMath::Min(Nearest, Other->Glass.Distance);
	}
	Params.SetFogStart(Nearest);
	Opening.Add({Format.View, Request->TryGetField(TEXT("id"))});
	bOutLater = true;
	return FString();
}

FString USMSubsystem::Set(const FJsonObject& Request)
{
	FString Path, Error;
	const TSharedPtr<FJsonValue> Value = Request.TryGetField(TEXT("value"));
	if (!Request.TryGetStringField(TEXT("path"), Path) || !Value)
	{
		return TEXT("set needs a path and a value");
	}
	double Ramp = 0.0;
	Request.TryGetNumberField(TEXT("ramp_s"), Ramp);
	Params.Set(Path, *Value, float(Ramp), Error);
	return Error;
}

FString USMSubsystem::SetCvar(const FJsonObject& Request)
{
	FString Name;
	const TSharedPtr<FJsonValue> Value = Request.TryGetField(TEXT("value"));
	FString Text;
	if (!Request.TryGetStringField(TEXT("name"), Name) || !Value || !Value->TryGetString(Text))
	{
		return TEXT("cvar needs a name and a value");
	}
	IConsoleVariable* Var = IConsoleManager::Get().FindConsoleVariable(*Name);
	if (!Var)
	{
		return FString::Printf(TEXT("no such cvar '%s'"), *Name);
	}
	Var->Set(*Text, ECVF_SetByConsole);
	return Var->GetString() == Text || FMath::IsNearlyEqual(Var->GetFloat(), FCString::Atof(*Text), 1e-3f) ? FString()
		: FString::Printf(TEXT("'%s' stayed at %s"), *Name, *Var->GetString());
}

TSharedPtr<FJsonObject> USMSubsystem::Stats() const
{
	float EncodeMs = 0.f;
	for (const auto& [Index, View] : Views)
	{
		EncodeMs = FMath::Max(EncodeMs, View->Encoder->GetEncodeMs());
	}
	const auto Round = [](double Value) { return FMath::RoundToDouble(Value * 100.0) / 100.0; };
	const TSharedPtr<FJsonObject> Out = MakeShared<FJsonObject>();
	Out->SetNumberField(TEXT("fps"), Round(DrawnRate));
	Out->SetNumberField(TEXT("gt_ms"), Round(FPlatformTime::ToMilliseconds(GGameThreadTime)));
	Out->SetNumberField(TEXT("rt_ms"), Round(FPlatformTime::ToMilliseconds(GRenderThreadTime)));
	Out->SetNumberField(TEXT("gpu_ms"), Round(FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles(0))));
	Out->SetNumberField(TEXT("feed_age_ms"), Round(State ? State->FeedAgeMs() : -1.0));
	Out->SetNumberField(TEXT("late"), TimeStep ? TimeStep->GetLate() : 0);
	Out->SetNumberField(TEXT("encode_ms"), Round(EncodeMs));
	Out->SetNumberField(TEXT("views"), Views.Num());
	Out->SetStringField(TEXT("map"), GetWorld()->GetOutermost()->GetName());
	Out->SetNumberField(TEXT("maps"), Maps);
	Out->SetNumberField(TEXT("vram_mb"), FMath::RoundToDouble(SMVideoMemoryMb()));
	return Out;
}
