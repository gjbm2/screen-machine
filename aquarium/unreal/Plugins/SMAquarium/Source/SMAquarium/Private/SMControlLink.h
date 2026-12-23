#pragma once

#include "SMSocket.h"

/** The control role: JSON lines in both directions. Requests wait here for the game thread, which answers when it can. */
class FSMControlLink : public FSMLinkThread
{
public:
	explicit FSMControlLink(const FIPv4Endpoint& Service);
	virtual ~FSMControlLink() override { Halt(); }

	/** Game thread. Session changes with each connection: what the last one opened is no longer wanted. */
	TSharedPtr<FJsonObject> Next();
	int32 GetSession() const { return Session; }

	/** Any thread. */
	void Reply(const TSharedPtr<FJsonValue>& Id, const FString& Error, TSharedPtr<FJsonObject> Fields = nullptr);
	/** Something the service did not ask about: {"event":"error","error":...}. */
	void Tell(const FString& Error, TSharedPtr<FJsonObject> Fields = nullptr);

	double SecondsAlone() const { return IsConnected() ? 0.0 : FPlatformTime::Seconds() - LastLinked; }

protected:
	virtual void Hello(FJsonObject& Line) override;
	virtual void Serve() override;
	virtual void Idle() override;

private:
	void Send(const TSharedRef<FJsonObject>& Line);

	TQueue<TSharedPtr<FJsonObject>, EQueueMode::Spsc> Requests;
	TQueue<TArray<uint8>, EQueueMode::Mpsc> Out;
	std::atomic<int32> Session{0};
	std::atomic<double> LastLinked;
};
