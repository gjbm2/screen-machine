#pragma once

#include "CoreMinimal.h"
#include "SMSocket.h"
#include <atomic>

class FTextureRenderTargetResource;
struct FSMEncoderCore;
struct FSMPanel;

/** The end of the process when the graphics driver will not answer: nothing else can free a thread stuck in it. */
void SMDie(const TCHAR* Why);

struct FSMVideoFormat
{
	int32 View = 0;
	FString Screen;
	int32 Width = 0, Height = 0, Fps = 60;		// as it is drawn
	int32 SentWidth = 0, SentHeight = 0;		// as it is encoded: larger than drawn for an HDR view, whose pictures nobody scales after this (SMRgbToP010.usf)
	int32 Preset = 4;			// of NVENC for an HDR view, 1 the fastest to 7
	int64 Bitrate = 120'000'000;
	bool bHdr = false;			// PQ in BT.2020, P010, HEVC Main10 (SMHdr.h); otherwise 8 bits of BT.709
	int32 HdrPeak = 1000;		// nits: said in the stream
	uint32 Epoch = 1;
};

/** One view's pictures to the service. Never drops a single frame of a run: when the line cannot keep up it lets
 *  everything go up to the next key frame, and asks for one. */
class FSMVideoLink : public FSMLinkThread
{
public:
	FSMVideoLink(const FIPv4Endpoint& Service, const FSMVideoFormat& Format);
	virtual ~FSMVideoLink() override { Halt(); }

	/** From the encoder's thread: a whole message, header and all. */
	void Push(TArray<uint8>&& Message, bool bKey);

	/** The encoder asks before each frame. */
	bool TakeKeyRequest() { return bWantKey.exchange(false); }
	void RequestKey() { bWantKey = true; }

protected:
	virtual void Hello(FJsonObject& Line) override;
	virtual void Serve() override;

private:
	static constexpr int32 MaxQueue = 8;

	const FSMVideoFormat Format;
	FCriticalSection Lock;
	TArray<TArray<uint8>> Queue;
	bool bWaitKey = true;		// nothing goes until a key frame does
	bool bGap = true;			// the next frame sent does not follow the one before
	std::atomic<bool> bWantKey{true};
};

/** One view's picture, from render target to HEVC: converts to NV12 on the GPU, encodes with NVENC on a thread of its
 *  own. Three frames can be on their way at once; a frame may only be drawn once it holds one of those places, which
 *  is also what keeps Unreal from running ahead of the GPU (with no window, nothing else does). */
class FSMEncoder : public TSharedFromThis<FSMEncoder, ESPMode::ThreadSafe>
{
public:
	static TSharedRef<FSMEncoder, ESPMode::ThreadSafe> Create(const FIPv4Endpoint& Service, const FSMVideoFormat& Format);
	~FSMEncoder();

	enum class EState : uint8 { Opening, Ready, Failed };
	EState GetState() const { return State; }
	FString GetError() const;

	/** Game thread: a place for the next frame, waiting up to WaitMs. */
	bool TakePlace(double WaitMs);
	bool HoldsPlace() const { return Held != INDEX_NONE; }
	/** Game thread: the picture just asked for, at At in that target, goes out as that frame. Uses up the place.
	 *  Gain: the brightness an HDR picture is drawn with, said in the stream when it is not 1, so that whoever lays something over it can take it back. Panel: text to write over it, said too. */
	void Submit(FTextureRenderTargetResource* Picture, FIntPoint At, uint32 Seq, double WorldTime, float Gain,
		const TSharedPtr<const FSMPanel, ESPMode::ThreadSafe>& Panel);
	/** Game thread: no more frames. What is on its way is finished and everything freed on the encoder's thread. */
	void Close();

	FSMVideoLink& GetLink() { return *Link; }
	float GetEncodeMs() const { return EncodeMs; }

	/** Any thread, now and then: ends the process if a frame has been stuck in the encoder. */
	static void CheckForHang();
	/** Waits for closed encoders to finish; false when one has not. */
	static bool WaitForAll(double Seconds);

private:
	FSMEncoder(const FIPv4Endpoint& Service, const FSMVideoFormat& Format);
	void Run();

	FSMVideoFormat Format;
	TUniquePtr<FSMVideoLink> Link;
	TUniquePtr<FSMEncoderCore> Core;		// freed by the encoder's thread, perhaps while the RHI still finishes Submit
	FEvent* DrawnEvent = FPlatformProcess::GetSynchEventFromPool(false);
	std::atomic<EState> State{EState::Opening};
	std::atomic<bool> bClosing{false};
	std::atomic<double> BusySince{0.0};
	std::atomic<float> EncodeMs{0.f};
	FString Error;		// written before State becomes Failed
	int32 Held = INDEX_NONE;
};
