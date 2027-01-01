// The picture's last step, before the engine's own encoding (its tone curve is off). What the jellies' sheets add up to is optical depth in colour
// (jellies_light.hlsl): here it becomes light, 1 - exp(-1.25 x depth) for each colour. Thin gel keeps the lamp's cast, thick or piled-up tissue
// pales towards white by itself and stops there: nothing burns out. Then the dark end is lifted as a screen shows it, and a grain of half a step
// hides the bands in the near-black. (Until 1 Jan a colour was also pulled towards white from 0.55 up, which a one-hue animal needed; the specks,
// which are still the lamp's own colour, now do that themselves: jellies_speck_light.hlsl.)
// The HDR pass (SMHdr.usf) takes this as an SDR picture up to a screen light of 0.6, a depth of 0.78, and opens what is above it up to the peak:
// keep the bodies under that and only lines, folds and gonads over it.
float3 v = max(Scene.rgb, 0.0);
float3 s = pow(1.0 - exp(-1.25 * v), 1.0 / 2.1);
float g = frac(52.9829189 * frac(dot(floor(Pixel), float2(0.06711056, 0.00583715)))) - 0.5;
s = saturate(s + g * (Grain / 255.0));
return float3(s.r <= 0.04045 ? s.r / 12.92 : pow((s.r + 0.055) / 1.055, 2.4), s.g <= 0.04045 ? s.g / 12.92 : pow((s.g + 0.055) / 1.055, 2.4),
              s.b <= 0.04045 ? s.b / 12.92 : pow((s.b + 0.055) / 1.055, 2.4));
