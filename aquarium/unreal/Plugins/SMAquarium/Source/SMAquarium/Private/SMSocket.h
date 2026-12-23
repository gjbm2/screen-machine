#pragma once

#include "CoreMinimal.h"
#include "HAL/Runnable.h"
#include "Interfaces/IPv4/IPv4Endpoint.h"
#include <atomic>

class FJsonObject;
class FRunnableThread;
class FSocket;

/** One JSON object as one line, UTF-8, with its newline. */
TArray<uint8> SMJsonLine(const TSharedRef<FJsonObject>& Object);

/** One role's connection to the service (docs/AQUARIUM.md section 3), on its own thread: connects out, says who it is,
 *  serves until the line drops, tries again each second. */
class FSMLinkThread : public FRunnable
{
public:
	FSMLinkThread(const TCHAR* InName, const FIPv4Endpoint& InService);
	virtual ~FSMLinkThread();

	/** A derived class calls Start() at the end of its constructor and Halt() first in its destructor. */
	void Start();
	void Halt();

	bool IsConnected() const { return bConnected; }

protected:
	/** The first line sent; role, pid, run and version are filled in already. */
	virtual void Hello(FJsonObject& Line) = 0;
	virtual void Serve() = 0;
	/** Called about once a second while there is no connection, and about ten times a second by a Serve that waits. */
	virtual void Idle() {}

	bool SendAll(const void* Data, int32 Size);
	bool ReceiveAll(void* Data, int32 Size);
	/** Waits up to WaitMs; false when the line has dropped. Got is 0 when nothing came. */
	bool ReceiveSome(uint8* Data, int32 Size, int32& Got, double WaitMs);

	std::atomic<bool> bStop{false};
	FEvent* Wake;

private:
	virtual uint32 Run() override;
	virtual void Stop() override { bStop = true; Wake->Trigger(); }
	bool Connect();

	FString Name;
	FIPv4Endpoint Service;
	FSocket* Socket = nullptr;
	FRunnableThread* Thread = nullptr;
	std::atomic<bool> bConnected{false};
};
