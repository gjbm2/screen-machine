#pragma once

#include "SMProtocol.h"

struct FSMMoment;

/** The SHAPE message: points that soft things are drawn from, a row an animal or a batch of specks (aquarium/service/shapes.py).
 *  It follows its tick's STATE. Every row of a message has as many points as the header's Flags say: each scene picks its own. */
namespace SM
{
	constexpr int32 ShapeMaxWidth = 2048;	// the most points a row can have
	constexpr int32 ShapeRows = 80;
	enum EShapeFlags : uint16 { Jumped = 1 };

#pragma pack(push, 1)
	struct FShapeRow
	{
		uint16 Row;
		uint16 Flags;
		float Range;	// cm that 32767 stands for
	};
#pragma pack(pop)
	static_assert(sizeof(FShapeRow) == 8);
}

/** Every row's points at one tick. */
struct FSMShape
{
	double Time = 0.0;
	uint32 Epoch = 0;
	int32 Width = 0;				// points in each row
	int32 At[SM::ShapeRows];		// a row's first value in Values; -1: not sent
	float Range[SM::ShapeRows];
	bool bJumped[SM::ShapeRows];
	TArray<int16> Values;

	bool Has(int32 Row) const { return At[Row] >= 0; }
};
using FSMShapePtr = TSharedPtr<const FSMShape, ESPMode::ThreadSafe>;

/** The last ticks' points, beside the snapshots of FSMStateLink. Empty, and without memory, until a SHAPE comes. */
class FSMShapeRing
{
public:
	/** The link's thread. Take: false when the message does not add up. */
	void Clear();
	bool Take(const SM::FHeader& Header, const TArray<uint8>& Payload);

	/** Any thread: the points of the moment's two ticks, and of all it passed. Null, or left out, where none came. */
	void Get(const FSMMoment& Moment, FSMShapePtr& A, FSMShapePtr& B, TArray<FSMShapePtr>& Passed) const;

private:
	static constexpr int32 RingSize = 16;	// as FSMStateLink's

	mutable FCriticalSection Lock;
	TArray<TSharedPtr<FSMShape, ESPMode::ThreadSafe>> Ring;		// oldest first
	TArray<TSharedPtr<FSMShape, ESPMode::ThreadSafe>> Spare;
};
