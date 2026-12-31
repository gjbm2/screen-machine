#include "SMStateLink.h"

#include "Dom/JsonObject.h"

FSMStateLink::FSMStateLink(const FIPv4Endpoint& Service)
	: FSMLinkThread(TEXT("SMState"), Service)
{
	Start();
}

void FSMStateLink::Hello(FJsonObject& Line)
{
	Line.SetStringField(TEXT("role"), TEXT("state"));
}

void FSMStateLink::Serve()
{
	{
		FScopeLock Hold(&Lock);
		Spare.Append(MoveTemp(Ring));
		Ring.Reset();
		Roster.Reset();
		OffsetCount = 0;
		++Session;
	}
	Shapes.Clear();
	SM::FHeader Header;
	while (ReceiveAll(&Header, sizeof(Header)))
	{
		if (Header.Magic != SM::Magic || Header.Version != SM::Version || Header.Size > SM::MaxPayload)
		{
			UE_LOG(LogSMAquarium, Error, TEXT("state: bad header (magic %08x version %d size %u): dropping the link"),
				Header.Magic, Header.Version, Header.Size);
			return;
		}
		const double Received = FPlatformTime::Seconds();
		Payload.SetNumUninitialized(Header.Size, EAllowShrinking::No);
		if (!ReceiveAll(Payload.GetData(), Header.Size))
		{
			return;
		}
		const bool bGood = Header.Type == SM::State ? TakeState(Header, Received) : Header.Type == SM::Roster ? TakeRoster(Header)
			: Header.Type == SM::Shape ? Shapes.Take(Header, Payload) : false;
		if (!bGood)
		{
			UE_LOG(LogSMAquarium, Error, TEXT("state: message of type %d, %u bytes, does not add up: dropping the link"), Header.Type, Header.Size);
			return;
		}
	}
}

bool FSMStateLink::TakeRoster(const SM::FHeader& Header)
{
	if (Header.Size % sizeof(SM::FRosterRow) != 0)
	{
		return false;
	}
	const TSharedRef<FSMRoster, ESPMode::ThreadSafe> New = MakeShared<FSMRoster, ESPMode::ThreadSafe>();
	New->Epoch = Header.Epoch;
	New->Rows.Append(reinterpret_cast<const SM::FRosterRow*>(Payload.GetData()), Header.Size / sizeof(SM::FRosterRow));
	UE_LOG(LogSMAquarium, Display, TEXT("state: roster %u, %d animals"), New->Epoch, New->Rows.Num());
	FScopeLock Hold(&Lock);
	Roster = New;
	return true;
}

bool FSMStateLink::TakeState(const SM::FHeader& Header, double Received)
{
	TSharedPtr<FSMSnapshot, ESPMode::ThreadSafe> Snap;
	{
		FScopeLock Hold(&Lock);
		if (!Roster || Roster->Epoch != Header.Epoch)
		{
			return true;	// not ours to draw yet
		}
		const int32 Free = Spare.IndexOfByPredicate([](const auto& S) { return S.IsUnique(); });
		if (Free != INDEX_NONE)
		{
			Snap = Spare[Free];
			Spare.RemoveAtSwap(Free);
		}
	}
	if (!Snap)
	{
		Snap = MakeShared<FSMSnapshot, ESPMode::ThreadSafe>();
	}
	Snap->Time = Header.Time;
	Snap->Epoch = Header.Epoch;
	Snap->Pools.Reset();
	Snap->Records.Reset();
	Snap->Extras.Reset();

	const uint8* At = Payload.GetData();
	const uint8* End = At + Header.Size;
	if (At + sizeof(SM::FSurge) > End)
	{
		return false;
	}
	FMemory::Memcpy(&Snap->Surge, At, sizeof(SM::FSurge));
	At += sizeof(SM::FSurge);
	for (int32 G = 0; G < Header.Index; ++G)
	{
		SM::FGroup Group;
		if (At + sizeof(Group) > End)
		{
			return false;
		}
		FMemory::Memcpy(&Group, At, sizeof(Group));
		At += sizeof(Group);
		const uint64 Bytes = uint64(Group.Count) * Group.Stride;
		const int32 Extra = int32(Group.Stride) - int32(sizeof(SM::FRec));
		if (Extra < 0 || Extra > SM::MaxExtra || Bytes > uint64(End - At))
		{
			return false;
		}
		Snap->Pools.Add({Group.Species, Group.First, Group.Count, Snap->Records.Num(), Extra, Snap->Extras.Num()});
		if (Extra == 0)
		{
			Snap->Records.Append(reinterpret_cast<const SM::FRec*>(At), Group.Count);
		}
		else
		{
			SM::FRec* Recs = Snap->Records.GetData() + Snap->Records.AddUninitialized(Group.Count);
			int8* Own = Snap->Extras.GetData() + Snap->Extras.AddUninitialized(Group.Count * Extra);
			for (uint32 I = 0; I < Group.Count; ++I)
			{
				FMemory::Memcpy(Recs + I, At + uint64(I) * Group.Stride, sizeof(SM::FRec));
				FMemory::Memcpy(Own + uint64(I) * Extra, At + uint64(I) * Group.Stride + sizeof(SM::FRec), Extra);
			}
		}
		At += Bytes;
	}
	if (At != End)
	{
		return false;
	}

	FScopeLock Hold(&Lock);
	if (Ring.Num() && Snap->Time <= Ring.Last()->Time)
	{
		Spare.Add(Snap);
		return true;
	}
	Ring.Add(Snap);
	if (Ring.Num() > RingSize)
	{
		Spare.Add(Ring[0]);
		Ring.RemoveAt(0);
	}
	Offsets[OffsetCount++ % DelayWindow] = Received - Snap->Time;
	LastReceived = Received;
	return true;
}

bool FSMStateLink::GetClock(double& OutLocalAtZero, int32& OutSession) const
{
	FScopeLock Hold(&Lock);
	OutSession = Session;
	if (OffsetCount == 0)
	{
		return false;
	}
	OutLocalAtZero = Offsets[0];
	for (int32 I = 1; I < FMath::Min(OffsetCount, DelayWindow); ++I)
	{
		OutLocalAtZero = FMath::Min(OutLocalAtZero, Offsets[I]);
	}
	return true;
}

bool FSMStateLink::GetMoment(double WorldTime, double LastTick, FSMMoment& Out) const
{
	constexpr double MaxAhead = 0.1;	// go on in a straight line this long when the next tick is late, then hold
	FScopeLock Hold(&Lock);
	if (Ring.IsEmpty())
	{
		return false;
	}
	int32 B = 0;
	while (B < Ring.Num() - 1 && Ring[B]->Time < WorldTime)
	{
		++B;
	}
	Out.B = Ring[B];
	Out.A = Ring[FMath::Max(0, B - 1)];
	const double Gap = Out.B->Time - Out.A->Time;
	Out.Alpha = Gap > 0.0 ? float((FMath::Min(WorldTime, Out.B->Time + MaxAhead) - Out.A->Time) / Gap) : 1.f;
	Out.Alpha = FMath::Max(Out.Alpha, 0.f);
	Out.Roster = Roster;
	Out.Passed.Reset();
	for (int32 I = 0; I <= B; ++I)
	{
		if (Ring[I]->Time > LastTick)
		{
			Out.Passed.Add(Ring[I]);
		}
	}
	return true;
}

double FSMStateLink::FeedAgeMs() const
{
	FScopeLock Hold(&Lock);
	return LastReceived > 0.0 ? (FPlatformTime::Seconds() - LastReceived) * 1000.0 : -1.0;
}
