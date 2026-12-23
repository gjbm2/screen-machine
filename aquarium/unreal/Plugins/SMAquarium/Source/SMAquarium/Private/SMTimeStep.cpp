#include "SMTimeStep.h"

#include "Misc/App.h"
#include "SMSubsystem.h"
#include "Stats/ThreadIdleStats.h"

bool USMTimeStep::UpdateTimeStep(UEngine* Engine)
{
	const double Before = GetFrameTime();
	USMSubsystem* Aquarium = USMSubsystem::Get();
	const double Wanted = Aquarium ? Aquarium->GetRate() : 60.0;
	if (Start == 0.0 || Wanted != Rate)
	{
		Rate = Wanted;
		Start = FPlatformTime::Seconds() - Frame / Rate;	// the count carries on
	}
	{
		UE::Stats::FThreadIdleStats::FScopeIdle Idle;
		const bool bDrawing = Aquarium && Aquarium->TakePlaces(100.0);
		const int64 Current = FMath::FloorToInt64((FPlatformTime::Seconds() - Start) * Rate);
		const int64 Next = FMath::Max(Frame + 1, Current);
		if (bDrawing)
		{
			Late += int32(Next - Frame - 1);
		}
		Frame = Next;
		// sleep most of the way and spin the rest: Windows wakes a sleeper up to a millisecond late
		while (true)
		{
			const double Left = GetFrameTime() - FPlatformTime::Seconds();
			if (Left <= 0.0)
			{
				break;
			}
			FPlatformProcess::SleepNoStats(Left > 0.002 ? float(Left - 0.002) : 0.f);
		}
	}
	UpdateApplicationLastTime();
	FApp::SetCurrentTime(GetFrameTime());
	FApp::SetDeltaTime(FMath::Clamp(GetFrameTime() - Before, 1e-4, 0.25));
	return false;
}
