// Style objects shared by the art stack of the controlled page and the art-only page.
// The media styles are copies of today's values in MediaDisplay.tsx and index.tsx; the mask layers
// animate opacity instead of background-color (rule 11). The controlled and art-only pages share all
// of them, so they render the same pixels for the same state (verified by screenshot diff; README.md).
import type React from "react";
import type { Fit } from "../control/protocol";

/** A clip base? The same test as MediaDisplay.tsx. */
export function isClip(src: string): boolean {
  return src.includes(".mp4");
}

/** The page's root container (index.tsx): the art stack. */
export const rootContainerStyle: React.CSSProperties = {
  position: "fixed",
  inset: 0,
  width: "100vw",
  height: "100vh",
  backgroundColor: "black",
};

/** MediaDisplay's container. */
export const mediaContainerStyle: React.CSSProperties = {
  position: "fixed",
  top: 0,
  left: 0,
  right: 0,
  bottom: 0,
  width: "100%",
  height: "100%",
  backgroundColor: "black",
  display: "flex",
  alignItems: "center",
  justifyContent: "center",
  pointerEvents: "none",
};

export function mediaStyle(fit: Fit): React.CSSProperties {
  return { width: "100%", height: "100%", objectFit: fit === "fill" ? "cover" : "contain" };
}

/**
 * Brightness layer: static black; MaskController writes `opacity` = 1 - brightness (LIVE_V1 §2.2
 * rule 11: compositor-only, the same alpha over black as today's rgba(0,0,0,1-brightness)).
 */
export const brightnessLayerStyle: React.CSSProperties = {
  position: "absolute",
  inset: 0,
  backgroundColor: "black",
  pointerEvents: "none",
  willChange: "opacity",
  zIndex: 5,
};

/**
 * Dither layer, just under the brightness layer: a fixed 64x64 blue-noise tile (art/dither64.png: black, its alpha the
 * noise, average 1/2), drawn with a plain blend, so each pixel is dimmed a little more or less than its neighbours.
 * MaskController writes its opacity and lowers the brightness layer's to keep the average (ditherDepth). A dim mask
 * leaves the art few output levels (at 0.02, 0-5 of 255), so a picture changing slowly (a transition, a clip) stepped
 * whole patches of the screen a level at once, a third to a half of their light: the screen seemed to waver (owner,
 * 16 Dec). With the dither the share of pixels a level up changes gradually instead. One tile pixel per device pixel.
 * A plain blend: an `overlay` blend made the N95 kiosk drop 30% of a clip's frames (2.5% without).
 */
export function ditherLayerStyle(url: string): React.CSSProperties {
  const px = 64 / (window.devicePixelRatio || 1);
  return {
    position: "absolute",
    inset: 0,
    backgroundImage: `url(${url})`,
    backgroundSize: `${px}px ${px}px`,
    imageRendering: "pixelated",
    pointerEvents: "none",
    willChange: "opacity",
    opacity: 0,
    zIndex: 4,
  };
}

/** Warm layer: MaskController writes background-color (no transition) and opacity. */
export const warmLayerStyle: React.CSSProperties = {
  position: "absolute",
  inset: 0,
  mixBlendMode: "multiply",
  pointerEvents: "none",
  willChange: "opacity",
  zIndex: 6,
};

/** Where a picture of `aspect` sits on the screen, fitted (contain) or filling (cover). */
export function boxFor(aspect: number, mode: Fit): React.CSSProperties {
  const W = window.innerWidth;
  const H = window.innerHeight;
  let w = W;
  let h = W / aspect;
  if (mode === "fill" ? h < H : h > H) {
    h = H;
    w = H * aspect;
  }
  return { position: "absolute", left: (W - w) / 2, top: (H - h) / 2, width: w, height: h };
}
