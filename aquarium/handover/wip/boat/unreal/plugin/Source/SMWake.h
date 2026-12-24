#pragma once

#include "CoreMinimal.h"
#include "RenderGraphFwd.h"

class FGlobalShaderMap;

/** A small boat on the sea (SMSea.h): the waves it makes, how it rides them, and the wash of its propeller. The sea's pass calls it
 *  between the waves and the caustics. While there is no boat, and none of its waves are left, it costs nothing. sm.Wake 0 turns it off. */
namespace SMWake
{
	constexpr int32 Size = 256;							// points a side of the wave map (SMWake.usf)
	constexpr int32 WashWidth = 2048, WashHeight = 192;	// pixels of the wash's picture, 1.4 cm each

	/** Where the service has it now, in Unreal's axes, metres. Rps: the propeller's turns a second. */
	struct FBoat
	{
		FVector2f At = FVector2f::ZeroVector;
		float Yaw = 0.f;
		float Rps = 0.f;
	};

	/** What one frame's passes need. */
	struct FMoment
	{
		bool bOn = false;
		bool bFresh = false;			// still water: nothing to do with the last frame
		bool bHere = false;
		int32 Steps = 1;
		float Dt = 0.f;					// of one step
		FVector2f At = FVector2f::ZeroVector, Ahead = FVector2f(1.f, 0.f), Mid = FVector2f::ZeroVector;
		FVector2f TrailAt = FVector2f::ZeroVector, TrailAhead = FVector2f(1.f, 0.f);
		float Speed = 0.f, Rps = 0.f, Turn = 0.f, OnFor = 0.f, Push = 0.f, Grow = 0.f;
		TArray<FVector4f, TInlineAllocator<8>> Boils;
		uint32 EmitFrom = 0, EmitCount = 0, Seed = 0;
		FVector3f JetGust = FVector3f::ZeroVector;
		float Side = 1.f;				// 1: it is seen from the trail's right
		float Stirred = 0.f;			// s: the eddies' own clock
		bool bWash = false;
	};

	/** Game thread, before Move: null when there is no boat. */
	void SetBoat(const FBoat* Boat);
	/** Game thread, once a frame. bJump: time has not run on from the last frame. */
	FMoment Move(float Dt, bool bJump);

	/** Render thread. SeaMove: this frame's. The three maps are the sea's (SMSeaTexture.h). */
	void Draw(FRDGBuilder& Graph, FGlobalShaderMap* Shaders, const FMoment& M, FRDGTextureRef SeaMove, const FVector4f& Surge0, float SwellPhase,
		FRDGTextureRef Wake, FRDGTextureRef WakeBefore, FRDGTextureRef Wash);
}
