#pragma once

#include "CoreMinimal.h"

/** What this process holds on the card that draws, MB, as Windows counts it (the "dedicated GPU memory" of the process in
 *  Task Manager): textures, buffers, the encoders' surfaces. Below zero when it cannot be read. */
double SMVideoMemoryMb();
