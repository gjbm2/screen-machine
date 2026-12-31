#pragma once

#include "SMProtocol.h"
#include "SMShape.h"
#include "SMSocket.h"

/** The world at one tick of the service. */
struct FSMSnapshot
{
	struct FPool
	{
		uint16 Species;
		uint32 First;
		uint32 Count;
		int32 At;		// its first record in Records
		int32 Extra;	// how many numbers of its own each animal has, and the first animal's first in Extras
		int32 ExtraAt;
	};
	double Time = 0.0;
	uint32 Epoch = 0;
	SM::FSurge Surge = {};
	TArray<FPool> Pools;
	TArray<SM::FRec> Records;
	TArray<int8> Extras;
};
using FSMSnapshotPtr = TSharedPtr<const FSMSnapshot, ESPMode::ThreadSafe>;

/** Who is in each slot, until the next one. */
struct FSMRoster
{
	uint32 Epoch = 0;
	TArray<SM::FRosterRow> Rows;
};
using FSMRosterPtr = TSharedPtr<const FSMRoster, ESPMode::ThreadSafe>;

/** What to draw at one world time: between A and B, Alpha of the way (a little over 1 when B is late). */
struct FSMMoment
{
	FSMSnapshotPtr A, B;
	float Alpha = 0.f;
	FSMRosterPtr Roster;
	TArray<FSMSnapshotPtr> Passed;	// the ticks newer than the last moment's B, up to and including B

	/** The swell's angle: u = A cos(k.x - this). */
	double SurgePhase(double Time) const { return double(B->Surge.Omega) * Time - B->Surge.Phase; }
};

/** Receives STATE, SHAPE and ROSTER, and estimates the service's clock. */
class FSMStateLink : public FSMLinkThread
{
public:
	explicit FSMStateLink(const FIPv4Endpoint& Service);
	virtual ~FSMStateLink() override { Halt(); }

	/** The local time (FPlatformTime::Seconds) at world time 0, taking the quickest delivery of the last two seconds as
	 *  no delay at all. False until a tick has come. Session changes with every new connection: a new world clock. */
	bool GetClock(double& OutLocalAtZero, int32& OutSession) const;

	/** False when there is nothing to draw yet. LastTick is the time of the last moment's B. */
	bool GetMoment(double WorldTime, double LastTick, FSMMoment& Out) const;

	/** The points that come with the ticks, if any do. */
	const FSMShapeRing& GetShapes() const { return Shapes; }

	double FeedAgeMs() const;

protected:
	virtual void Hello(FJsonObject& Line) override;
	virtual void Serve() override;

private:
	bool TakeState(const SM::FHeader& Header, double Received);
	bool TakeRoster(const SM::FHeader& Header);

	static constexpr int32 RingSize = 16;
	static constexpr int32 DelayWindow = 120;

	mutable FCriticalSection Lock;
	TArray<TSharedPtr<FSMSnapshot, ESPMode::ThreadSafe>> Ring;	// oldest first
	TArray<TSharedPtr<FSMSnapshot, ESPMode::ThreadSafe>> Spare;
	FSMShapeRing Shapes;	// has its own lock
	FSMRosterPtr Roster;
	double Offsets[DelayWindow];
	int32 OffsetCount = 0;
	int32 Session = 0;
	double LastReceived = 0.0;

	TArray<uint8> Payload;
};
