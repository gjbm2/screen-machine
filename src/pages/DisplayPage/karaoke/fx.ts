// The karaoke layer's look switches, for A/Bs on the TVs (rendering budget: KaraokeLayer.tsx's head note).
//
//   ?kback=none (default) | band | pill nothing behind the lyrics here: the soft band is drawn into the live stream
//                                       by the renderer (stream_service/lyric_band.py; owner, 2 Dec: "it's what gpus
//                                       are for"); band: the same band drawn here (a page off the live video); pill
//   ?ktext=outline (default) | shadow | ring | none
//                                       outline: a dark stroke painted under the fill (no blur);
//                                       shadow: one hard drop shadow; ring: four hard shadows; none: plain text
//
// window.__smKaraokeFx = { back, text } (set over DevTools) overrides them live, without a reload: the layer reads
// them each frame while a song is up. ?karaoke=off on the display page unmounts the whole layer (index.tsx).

import type { CSSProperties } from "react";

export type KBack = "pill" | "band" | "none";
export type KText = "outline" | "shadow" | "ring" | "none";
export type KFx = { back: KBack; text: KText };

const BACKS: KBack[] = ["pill", "band", "none"];
const TEXTS: KText[] = ["outline", "shadow", "ring", "none"];
let fromUrl: KFx | null = null;

export function karaokeFx(): KFx {
  if (!fromUrl) {
    let q: URLSearchParams;
    try {
      q = new URLSearchParams(window.location.search);
    } catch {
      q = new URLSearchParams();
    }
    const b = q.get("kback") as KBack | null;
    const t = q.get("ktext") as KText | null;
    fromUrl = { back: b && BACKS.includes(b) ? b : "none", text: t && TEXTS.includes(t) ? t : "outline" };
  }
  const o = (globalThis as unknown as { __smKaraokeFx?: Partial<KFx> }).__smKaraokeFx;
  if (!o) return fromUrl;
  return {
    back: o.back && BACKS.includes(o.back) ? o.back : fromUrl.back,
    text: o.text && TEXTS.includes(o.text) ? o.text : fromUrl.text,
  };
}

const TEXT_STYLES: Record<KText, CSSProperties> = {
  // A stroke painted under the fill: 0.035em of dark shows round each letter, the letter keeps its own weight.
  outline: { WebkitTextStroke: "0.07em rgba(0,0,0,0.85)", paintOrder: "stroke fill" },
  shadow: { textShadow: "0 0.05em 0 rgba(0,0,0,0.9)" },
  ring: {
    textShadow:
      "0.03em 0.03em 0 rgba(0,0,0,0.85), -0.03em 0.03em 0 rgba(0,0,0,0.85), 0.03em -0.03em 0 rgba(0,0,0,0.85), -0.03em -0.03em 0 rgba(0,0,0,0.85)",
  },
  none: {},
};
const WHITE: Record<KText, CSSProperties> = Object.fromEntries(
  TEXTS.map((k) => [k, { color: "#fff", ...TEXT_STYLES[k] }]),
) as Record<KText, CSSProperties>;

/** White text with the chosen edge (one shared object per choice: React sees the same style each frame). */
export function textFx(): CSSProperties {
  return WHITE[karaokeFx().text];
}

/** Text on a solid dark card: one hard drop shadow is all it needs. */
export const CARD_TEXT: CSSProperties = { color: "#fff", textShadow: "0 0.05em 0 rgba(0,0,0,0.8)" };
