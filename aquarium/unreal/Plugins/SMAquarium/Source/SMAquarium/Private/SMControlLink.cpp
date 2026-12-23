#include "SMControlLink.h"

#include "Dom/JsonObject.h"
#include "Serialization/JsonSerializer.h"
#include "SMEncoder.h"
#include "SMProtocol.h"

FSMControlLink::FSMControlLink(const FIPv4Endpoint& Service)
	: FSMLinkThread(TEXT("SMControl"), Service)
	, LastLinked(FPlatformTime::Seconds())
{
	Start();
}

void FSMControlLink::Hello(FJsonObject& Line)
{
	Line.SetStringField(TEXT("role"), TEXT("control"));
}

void FSMControlLink::Idle()
{
	FSMEncoder::CheckForHang();		// this thread is the one that never waits for the GPU
}

void FSMControlLink::Serve()
{
	++Session;
	TArray<uint8> Pending;
	uint8 Chunk[4096];
	while (!bStop)
	{
		int32 Got = 0;
		if (!ReceiveSome(Chunk, sizeof(Chunk), Got, 10))
		{
			break;
		}
		Pending.Append(Chunk, Got);
		int32 End;
		while (Pending.Find('\n', End))
		{
			const FString Text(FUTF8ToTCHAR(reinterpret_cast<const ANSICHAR*>(Pending.GetData()), End));
			Pending.RemoveAt(0, End + 1);
			TSharedPtr<FJsonObject> Request;
			if (FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Request) && Request)
			{
				Requests.Enqueue(Request);
			}
			else
			{
				Tell(FString::Printf(TEXT("not a JSON object: %s"), *Text.Left(200)));
			}
		}
		if (Pending.Num() > 1 << 20)
		{
			UE_LOG(LogSMAquarium, Error, TEXT("control: a line over 1 MB: dropping the link"));
			break;
		}
		TArray<uint8> Line;
		while (Out.Dequeue(Line))
		{
			if (!SendAll(Line.GetData(), Line.Num()))
			{
				LastLinked = FPlatformTime::Seconds();
				return;
			}
		}
		Idle();
	}
	LastLinked = FPlatformTime::Seconds();
}

TSharedPtr<FJsonObject> FSMControlLink::Next()
{
	TSharedPtr<FJsonObject> Request;
	Requests.Dequeue(Request);
	return Request;
}

void FSMControlLink::Send(const TSharedRef<FJsonObject>& Line)
{
	Out.Enqueue(SMJsonLine(Line));
}

void FSMControlLink::Reply(const TSharedPtr<FJsonValue>& Id, const FString& Error, TSharedPtr<FJsonObject> Fields)
{
	const TSharedRef<FJsonObject> Line = Fields ? Fields.ToSharedRef() : MakeShared<FJsonObject>();
	Line->SetField(TEXT("id"), Id ? Id : MakeShared<FJsonValueNull>());
	Line->SetBoolField(TEXT("ok"), Error.IsEmpty());
	if (!Error.IsEmpty())
	{
		Line->SetStringField(TEXT("error"), Error);
		UE_LOG(LogSMAquarium, Warning, TEXT("control: %s"), *Error);
	}
	Send(Line);
}

void FSMControlLink::Tell(const FString& Error, TSharedPtr<FJsonObject> Fields)
{
	UE_LOG(LogSMAquarium, Error, TEXT("%s"), *Error);
	const TSharedRef<FJsonObject> Line = Fields ? Fields.ToSharedRef() : MakeShared<FJsonObject>();
	Line->SetStringField(TEXT("event"), TEXT("error"));
	Line->SetStringField(TEXT("error"), Error);
	Send(Line);
}
