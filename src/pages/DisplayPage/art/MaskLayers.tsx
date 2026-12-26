// The brightness and warm layers, written imperatively by a MaskController (no React state per value).
// The warm layer is not rendered with ?nocolour, exactly as today.
// `dither` (the TV page): the blue-noise layer under them that keeps a dim mask from stepping (styles.ts). Not on an HDR
// screen: its 10-bit signal has fine steps in the dark, and there the layer took a third of the N95's graphics chip (26 Dec:
// art clips on both TVs 18 frames a second with it, 30 without, and a live picture on the other TV down to 46).
import { useMemo } from "react";
import { brightnessLayerStyle, ditherLayerStyle, warmLayerStyle } from "./styles";
import type { MaskController } from "./MaskController";
import ditherUrl from "./dither64.png";

export function MaskLayers({ controller, noColour, dither = false }: { controller: MaskController; noColour: boolean; dither?: boolean }) {
  const ditherStyle = useMemo(() => ditherLayerStyle(ditherUrl), []);
  const hdr = useMemo(() => window.matchMedia("(dynamic-range: high)").matches, []);
  return (
    <>
      {dither && !hdr && <div ref={controller.attachDither} data-sm-mask="dither" style={ditherStyle} />}
      <div ref={controller.attachBrightness} data-sm-mask="brightness" style={brightnessLayerStyle} />
      {!noColour && <div ref={controller.attachWarm} data-sm-mask="warm" style={warmLayerStyle} />}
    </>
  );
}
