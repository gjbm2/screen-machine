#include "SMShape.h"

#include "SMStateLink.h"

void FSMShapeRing::Clear()
{
	FScopeLock Hold(&Lock);
	Ring.Empty();
	Spare.Empty();
}

bool FSMShapeRing::Take(const SM::FHeader& Header, const TArray<uint8>& Payload)
{
	const int32 Width = Header.Flags;
	const int32 RowValues = Width * 4;
	const int32 Rows = Header.Index;
	const int32 HeadBytes = Rows * sizeof(SM::FShapeRow);
	if (Width < 1 || Width > SM::ShapeMaxWidth || Rows > SM::ShapeRows || Payload.Num() != HeadBytes + Rows * RowValues * int32(sizeof(int16)))
	{
		return false;
	}
	TSharedPtr<FSMShape, ESPMode::ThreadSafe> Shape;
	{
		FScopeLock Hold(&Lock);
		const int32 Free = Spare.IndexOfByPredicate([](const auto& S) { return S.IsUnique(); });
		if (Free != INDEX_NONE)
		{
			Shape = Spare[Free];
			Spare.RemoveAtSwap(Free);
		}
	}
	if (!Shape)
	{
		Shape = MakeShared<FSMShape, ESPMode::ThreadSafe>();
	}
	Shape->Time = Header.Time;
	Shape->Epoch = Header.Epoch;
	Shape->Width = Width;
	for (int32 Row = 0; Row < SM::ShapeRows; ++Row)
	{
		Shape->At[Row] = -1;
		Shape->Range[Row] = 0.f;
		Shape->bJumped[Row] = false;
	}
	for (int32 I = 0; I < Rows; ++I)
	{
		SM::FShapeRow Head;
		FMemory::Memcpy(&Head, Payload.GetData() + I * sizeof(Head), sizeof(Head));
		if (Head.Row >= SM::ShapeRows || Shape->Has(Head.Row) || !(Head.Range >= 0.f && Head.Range <= 1e5f))
		{
			return false;
		}
		Shape->At[Head.Row] = I * RowValues;
		Shape->Range[Head.Row] = Head.Range;
		Shape->bJumped[Head.Row] = (Head.Flags & SM::Jumped) != 0;
	}
	Shape->Values.SetNumUninitialized(Rows * RowValues, EAllowShrinking::No);
	FMemory::Memcpy(Shape->Values.GetData(), Payload.GetData() + HeadBytes, Shape->Values.NumBytes());

	FScopeLock Hold(&Lock);
	if (Ring.Num() && Shape->Time <= Ring.Last()->Time)
	{
		Spare.Add(Shape);
		return true;
	}
	Ring.Add(Shape);
	if (Ring.Num() > RingSize)
	{
		Spare.Add(Ring[0]);
		Ring.RemoveAt(0);
	}
	return true;
}

void FSMShapeRing::Get(const FSMMoment& Moment, FSMShapePtr& A, FSMShapePtr& B, TArray<FSMShapePtr>& Passed) const
{
	FScopeLock Hold(&Lock);
	for (const auto& Shape : Ring)
	{
		const auto IsOf = [&Shape](const FSMSnapshotPtr& Snap) { return Snap->Time == Shape->Time && Snap->Epoch == Shape->Epoch; };
		if (IsOf(Moment.A))
		{
			A = Shape;
		}
		if (IsOf(Moment.B))
		{
			B = Shape;
		}
		if (Moment.Passed.ContainsByPredicate(IsOf))
		{
			Passed.Add(Shape);
		}
	}
}
