#pragma once

#include "SMSeaTexture.h"

class FRHITexture;

/** The sea above the reef: a wind sea in three tiles by fast Fourier transform (ported from GodotOceanWaves), the gusts that cross
 *  it, and the light that it focuses. Drawn once a frame for the world that is playing, before its views; in the game and in the
 *  editor's renders alike. Materials read the maps through USMSeaTexture and Shaders/Private/SMSeaSample.ush. With none of those
 *  loaded it costs nothing. The console variables sm.Sea.* set it. */
namespace SMSea
{
	void Start();
	void Stop();

	/** Any thread. Width, slices, mips. */
	FIntVector GetSize(ESMSeaMap Map);
	/** All are square but the wash. */
	int32 GetHeight(ESMSeaMap Map);
	/** Game thread: the maps exist, and are calm water until the first frame. */
	void MakeMaps();
	/** Render thread. */
	FRHITexture* GetMap(ESMSeaMap Map);
	void CountUsers(int32 Change);
}
