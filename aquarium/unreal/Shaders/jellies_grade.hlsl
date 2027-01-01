// The picture's last step, before the engine's own encoding (its tone curve is off): the one place where what the sheets added up becomes light.
// Scene holds three sums (jellies_light.hlsl): red the light of gel and tissue, green the depth of stuff in the way, blue the gonads' light.
// 1. The resolve, once a pixel: the pile is opaque by a = 1 - exp(-1.25 depth) and its light is the mean light of what is in it, times a. Thin
//    things show as before; a dense pile stops at the light that reaches it. (Emission and absorption mixed evenly along the sight; it is also
//    what weighted blended transparency comes to with even weights: aquarium/handover/wip/jellies/look3-gel.md, 2.1.)
// 2. The colour, from how dense the pile is: thin, the lamp's own hue (Hue.x); dense, nearly white (Hue.y), by (1 - a)^Hue.z. It pales as a
//    camera's picture of a coloured light does, each colour by its own power (the lamp's hue to the power of what is left of it), so a blue goes
//    through azure to white, its green ahead of its red. Mixed with white instead, red and green rise together and the gel is lavender: a tint
//    laid on the animal, where the other is light in it (1 Jan, both drawn). Film.z: a pile in dim light is taken as that much thinner, as a camera
//    does it. At 1 a far animal is blue all through and, sharp as it still is, a flat blue disc; at 0 a pile of dim animals is grey-cream.
//    The lamp's colour is taken half-way between as it is sent and stretched to full (over the root of its largest part). The service keeps its
//    lightness the same along its drift (service/glow.py): as sent, the blue-green end was a dull teal beside the blue, for a deep blue looks
//    brighter than it measures; stretched to full, as until the realism pass, that end was nearly three times as bright. Half-way the ends look
//    alike (1 Jan, by eye on the processor's pictures; not on a TV). Hue.w: how bright the pure hue is beside white.
//    The gonads add their own colour (Warm), leaning a little to the lamp's (Pale.z).
// 3. The camera: exposure (Film.x), straight up to a shoulder and then rolling to full (Film.y: the higher the later and harder), each colour
//    by itself. The resolve has bounded the light already; a second soft curve on top left nothing over the HDR knee (1 Jan, look3-plan stage 0).
//    The HDR pass (SMHdr.usf) takes this as an SDR picture and opens each pixel whose BRIGHTEST colour is over 0.6 of full, up to the peak. A
//    blue body's blue runs far ahead of its brightness, so judge exposure, shoulder and Hue.w by that rule (not by luminance): bodies stay
//    under it, and the lines, rims and the limbs of the animals near the lamp pass it.
// Then the dark end is lifted as a screen shows it, and a grain of half a step hides the bands in the near-black. Black water stays 0.
float depth = max(Scene.g, 0.0), lit = max(Scene.r, 0.0), warm = max(Scene.b, 0.0);
float t = 1.25 * depth, a = 1.0 - exp(-t), k = t > 0.0001 ? a / t : 1.0;
float dim = t > 0.0001 ? min(1.25 * (lit + warm) / t, 1.0) : 1.0;                                  // the light that reaches this pile, at most 1
float sat = Hue.y + (Hue.x - Hue.y) * pow(max(1.0 - a * pow(max(dim, 0.0001), Film.z), 0.0), Hue.z);
float3 lamp = max(Tint.rgb, 0.004);
float top = max(lamp.r, max(lamp.g, lamp.b));
float3 hue = max(lamp * (1.0 / top), 0.04);                                                       // no lamp purer than the scene's own blue: the blue-green end has next to no red, and stayed a hard teal all the way up
float3 v = (pow(hue, sat) * (pow(top, 0.5 * sat) * (1.0 + (Hue.w - 1.0) * sat)) * lit + Warm.rgb * pow(hue, Pale.z) * warm) * (1.25 * k * Film.x);
v = v * pow(1.0 + pow(v, Film.y), -1.0 / Film.y);
float3 s = pow(v, 1.0 / 2.1);
float g = frac(52.9829189 * frac(dot(floor(Pixel), float2(0.06711056, 0.00583715)))) - 0.5;
s = saturate(s + g * (Grain / 255.0));
return float3(s.r <= 0.04045 ? s.r / 12.92 : pow((s.r + 0.055) / 1.055, 2.4), s.g <= 0.04045 ? s.g / 12.92 : pow((s.g + 0.055) / 1.055, 2.4),
              s.b <= 0.04045 ? s.b / 12.92 : pow((s.b + 0.055) / 1.055, 2.4));
