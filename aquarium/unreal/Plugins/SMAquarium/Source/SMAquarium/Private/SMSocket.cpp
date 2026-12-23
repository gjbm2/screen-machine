#include "SMSocket.h"

#include "Dom/JsonObject.h"
#include "HAL/PlatformProcess.h"
#include "HAL/RunnableThread.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Policies/CondensedJsonPrintPolicy.h"
#include "Serialization/JsonSerializer.h"
#include "SMProtocol.h"
#include "SocketSubsystem.h"
#include "Sockets.h"

TArray<uint8> SMJsonLine(const TSharedRef<FJsonObject>& Object)
{
	FString Text;
	FJsonSerializer::Serialize(Object, TJsonWriterFactory<TCHAR, TCondensedJsonPrintPolicy<TCHAR>>::Create(&Text));
	Text += TEXT("\n");
	const FTCHARToUTF8 Utf8(*Text);
	return TArray<uint8>(reinterpret_cast<const uint8*>(Utf8.Get()), Utf8.Length());
}

FSMLinkThread::FSMLinkThread(const TCHAR* InName, const FIPv4Endpoint& InService)
	: Wake(FPlatformProcess::GetSynchEventFromPool(false))
	, Name(InName)
	, Service(InService)
{
}

FSMLinkThread::~FSMLinkThread()
{
	check(!Thread);
	FPlatformProcess::ReturnSynchEventToPool(Wake);
}

void FSMLinkThread::Start()
{
	Thread = FRunnableThread::Create(this, *Name, 256 * 1024, TPri_AboveNormal);
}

void FSMLinkThread::Halt()
{
	if (Thread)
	{
		Thread->Kill(true);
		delete Thread;
		Thread = nullptr;
	}
}

uint32 FSMLinkThread::Run()
{
	bool bTold = false;
	while (!bStop)
	{
		if (Connect())
		{
			UE_LOG(LogSMAquarium, Display, TEXT("%s: linked to %s"), *Name, *Service.ToString());
			bConnected = true;
			Serve();
			bConnected = false;
			bTold = false;
			UE_LOG(LogSMAquarium, Display, TEXT("%s: link closed"), *Name);
		}
		else if (!bTold && !bStop)
		{
			UE_LOG(LogSMAquarium, Warning, TEXT("%s: nothing answers at %s; trying each second"), *Name, *Service.ToString());
			bTold = true;
		}
		if (Socket)
		{
			Socket->Close();
			ISocketSubsystem::Get(PLATFORM_SOCKETSUBSYSTEM)->DestroySocket(Socket);
			Socket = nullptr;
		}
		Idle();
		if (!bStop)
		{
			Wake->Wait(1000);
		}
	}
	return 0;
}

bool FSMLinkThread::Connect()
{
	Socket = ISocketSubsystem::Get(PLATFORM_SOCKETSUBSYSTEM)->CreateSocket(NAME_Stream, *Name, FNetworkProtocolTypes::IPv4);
	if (!Socket)
	{
		return false;
	}
	int32 Actual = 0;
	Socket->SetNonBlocking(true);
	Socket->SetNoDelay(true);
	Socket->SetSendBufferSize(4 << 20, Actual);
	Socket->SetReceiveBufferSize(1 << 20, Actual);
	if (!Socket->Connect(*Service.ToInternetAddr()) || !Socket->Wait(ESocketWaitConditions::WaitForWrite, FTimespan::FromSeconds(1))
		|| Socket->GetConnectionState() != SCS_Connected)
	{
		return false;
	}
	FString RunId;
	FParse::Value(FCommandLine::Get(), TEXT("SMRun="), RunId);
	const TSharedRef<FJsonObject> Line = MakeShared<FJsonObject>();
	Line->SetNumberField(TEXT("v"), SM::Version);
	Line->SetNumberField(TEXT("pid"), FPlatformProcess::GetCurrentProcessId());
	Line->SetStringField(TEXT("run"), RunId);
	Hello(*Line);
	const TArray<uint8> Bytes = SMJsonLine(Line);
	return SendAll(Bytes.GetData(), Bytes.Num());
}

bool FSMLinkThread::SendAll(const void* Data, int32 Size)
{
	const uint8* At = static_cast<const uint8*>(Data);
	while (Size > 0 && !bStop)
	{
		int32 Sent = 0;
		if (Socket->Send(At, Size, Sent))
		{
			At += Sent;
			Size -= Sent;
		}
		else if (ISocketSubsystem::Get(PLATFORM_SOCKETSUBSYSTEM)->GetLastErrorCode() == SE_EWOULDBLOCK)
		{
			Socket->Wait(ESocketWaitConditions::WaitForWrite, FTimespan::FromMilliseconds(100));
		}
		else
		{
			return false;
		}
	}
	return Size == 0;
}

bool FSMLinkThread::ReceiveSome(uint8* Data, int32 Size, int32& Got, double WaitMs)
{
	Got = 0;
	return !Socket->Wait(ESocketWaitConditions::WaitForRead, FTimespan::FromMilliseconds(WaitMs)) || Socket->Recv(Data, Size, Got);
}

bool FSMLinkThread::ReceiveAll(void* Data, int32 Size)
{
	uint8* At = static_cast<uint8*>(Data);
	while (Size > 0 && !bStop)
	{
		int32 Got = 0;
		if (!ReceiveSome(At, Size, Got, 100))
		{
			return false;
		}
		At += Got;
		Size -= Got;
	}
	return Size == 0;
}
