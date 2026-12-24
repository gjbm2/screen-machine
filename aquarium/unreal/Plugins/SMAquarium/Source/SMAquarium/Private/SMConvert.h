#pragma once

#include "RenderGraphFwd.h"
#include "Math/IntPoint.h"

/** Adds the pass that turns the finished picture, Size of the texture from At, into NV12's two planes, as textures of their own. */
void SMAddNv12Pass(FRDGBuilder& Graph, FRDGTextureRef Picture, FIntPoint At, FIntPoint Size, uint32 Frame, FRDGTextureRef& OutLuma, FRDGTextureRef& OutChroma);
