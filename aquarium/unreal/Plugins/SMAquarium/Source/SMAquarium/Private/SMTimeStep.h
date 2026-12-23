#pragma once

#include "Engine/EngineCustomTimeStep.h"
#include "SMTimeStep.generated.h"

/** Unreal's pace: frames start on a fixed grid (t0 + n / rate) and only once every view that will be drawn has a free
 *  place in its encoder. A frame that cannot start in time is left out, and its number with it. */
UCLASS()
class USMTimeStep : public UEngineCustomTimeStep
{
	GENERATED_BODY()

public:
	virtual bool Initialize(UEngine* Engine) override { return true; }
	virtual void Shutdown(UEngine* Engine) override {}
	virtual bool UpdateTimeStep(UEngine* Engine) override;
	virtual ECustomTimeStepSynchronizationState GetSynchronizationState() const override { return ECustomTimeStepSynchronizationState::Synchronized; }

	uint32 GetFrame() const { return uint32(Frame); }
	/** When this frame was due to start, on FPlatformTime's clock. */
	double GetFrameTime() const { return Start + Frame / Rate; }
	int32 GetLate() const { return Late; }

private:
	double Start = 0.0;
	double Rate = 60.0;
	int64 Frame = 0;
	int32 Late = 0;
};
