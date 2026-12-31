#pragma once

#include "RenderGraphFwd.h"
#include "Containers/Array.h"
#include "Math/IntPoint.h"

/** A panel of text over an HDR view, as control sends it (op view_panel), in pixels of what is sent. */
struct FSMPanel
{
	FIntPoint At = FIntPoint::ZeroValue;		// even
	FIntPoint Size = FIntPoint::ZeroValue;		// even, the width a multiple of 4
	uint16 Serial = 0;							// said in the stream with every picture that has it
	TArray<uint32> Cells;						// four pixels in each: SMPanel.usf
};

/** Adds the pass that turns the finished picture, Size of the texture from At, into NV12's two planes, as textures of their own. */
void SMAddNv12Pass(FRDGBuilder& Graph, FRDGTextureRef Picture, FIntPoint At, FIntPoint Size, uint32 Frame, FRDGTextureRef& OutLuma, FRDGTextureRef& OutChroma);
/** Writes the panel over P010's two planes. */
void SMAddPanelPass(FRDGBuilder& Graph, const FSMPanel& Panel, FRDGTextureRef Luma, FRDGTextureRef Chroma);
/** The same for an HDR view's picture: P010's two planes, of Sent pixels. Where that is more than Size the picture is scaled up, and sharpened, here. */
void SMAddP010Pass(FRDGBuilder& Graph, FRDGTextureRef Picture, FIntPoint At, FIntPoint Size, FIntPoint Sent, uint32 Frame, FRDGTextureRef& OutLuma, FRDGTextureRef& OutChroma);
