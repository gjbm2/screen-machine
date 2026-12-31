#pragma once

#include "CoreMinimal.h"

/** The aquarium's wire formats: the C++ copy of aquarium/service/protocol.py (docs/AQUARIUM.md section 3). */
namespace SM
{
	constexpr uint32 Magic = 0x51414D53;	// "SMAQ"
	constexpr uint8 Version = 1;
	constexpr uint32 MaxPayload = 16u << 20;
	constexpr int32 MaxExtra = 64;		// the most numbers of its own that a species can have after its FRec

	enum EType : uint8 { State = 1, Roster = 2, Video = 3, Shape = 4 };
	enum EVideoFlags : uint16 { Key = 1, Discontinuity = 2 };
	enum ERecFlags : uint8 { Hidden = 1, Teleport = 2 };

#pragma pack(push, 1)
	struct FHeader
	{
		uint32 Magic;
		uint8 Version;
		uint8 Type;
		uint16 Flags;
		uint32 Size;
		uint32 Seq;
		double Time;
		uint16 Index;
		uint16 Reserved;
		uint32 Epoch;
	};

	/** World frame, metres and radians: dir along world x and z, u = A cos(k.x - Omega t + Phase), t the message's world time. */
	struct FSurge
	{
		float DirX, DirZ, Amplitude, Wavenumber, Omega, Phase, CurrentX, CurrentZ;
	};

	struct FGroup
	{
		uint16 Species;
		uint16 Stride;		// an animal's bytes: its FRec, then an int8 for each of the species' own numbers
		uint32 Count;
		uint32 First;
		uint32 Flags;
	};

	struct FRec
	{
		float P[3];
		int16 Q[4];
		uint16 Phase;
		uint16 Pect;
		uint8 Amp;
		uint8 PectAmp;
		int8 Bend;
		uint8 Flags;
		int8 K[3];
		uint8 Spare;
	};

	struct FRosterRow
	{
		uint32 Slot;
		uint16 Species;
		uint16 Variant;
		float Scale;
		uint8 Tint[4];
		uint32 Seed;
	};
#pragma pack(pop)

	static_assert(sizeof(FHeader) == 32 && sizeof(FSurge) == 32 && sizeof(FGroup) == 16 && sizeof(FRec) == 32 && sizeof(FRosterRow) == 20);

	/** World metres (x right, y up, view along -z) to Unreal centimetres (X = -z, Y = x, Z = y). */
	inline FVector ToUnreal(const FVector& World)
	{
		return FVector(-World.Z, World.X, World.Y) * 100.0;
	}
}

DECLARE_LOG_CATEGORY_EXTERN(LogSMAquarium, Log, All);
