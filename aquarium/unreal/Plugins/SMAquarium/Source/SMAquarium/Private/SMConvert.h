#pragma once

#include "RenderGraphFwd.h"
#include "Math/IntPoint.h"

/** Adds the pass that turns the finished picture into NV12's two planes, as textures of their own. */
void SMAddNv12Pass(FRDGBuilder& Graph, FRDGTextureRef Picture, FIntPoint Size, uint32 Frame, FRDGTextureRef& OutLuma, FRDGTextureRef& OutChroma);
