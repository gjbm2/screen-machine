// The picture's last step, before the engine's own encoding (its tone curve is off): the one place where what the sheets added up becomes light.
// Scene holds three sums (jellies_light.hlsl): red the light of gel and tissue, green the depth of stuff in the way, blue the gonads' light.
// 0. The lens (stage 3 of the realism pass; aquarium/handover/wip/jellies/look3-camera.md, 5, "a pass of our own"). The picture is sharp from the
//    glass to Depth.y metres behind it; further back each point's light is spread over a blur disc that grows as a lens's does, by the difference
//    of the two distances in dioptres times the opening (Lens.x, cm), up to Lens.y pixels across in a 2160-line picture. This pixel gathers from
//    itself and sixteen fixed places round it (eight opposite pairs on a spiral, even in area), and each of those gives what ITS OWN disc brings
//    here: its distance is the scene's depth there, which the animals write in their second pass (aq_jellies.py, moon(velocity=True)). A tap's
//    pair k counts by saturate(x / 2 - k), x = 16 (its disc / the widest)^2, over 1 + x: those shares add up to 1 for any disc, so light is
//    neither made nor lost, a sharp point gives nothing away (the near animals are untouched to the last bit), and nothing steps as an animal
//    swims back through the limit. Every tap is turned into light by its own sums (1 and 2 below) before it is added: a lens spreads light, not
//    depth, and a far animal's pale lines melt into its blue. The taps never change, so nothing boils.
//    The depth is one a pixel, the nearest sheet's: a far animal stays sharp where a near one lies over it. Where there is nothing but the
//    water's wall (further back than 0.8 of Wall) a point counts as sharp: that is a speck, which is not in the depth and stays a point.
//    No halo here: seventeen taps make an even band with a hard rim of a bright line's glow (drawn, 2 Jan). The halo is the engine's bloom at
//    its one smallest size (aq_jellies.py, post()).
// 1. The resolve, once a pixel: the pile is opaque by a = 1 - exp(-1.25 depth) and its light is the mean light of what is in it, times a. Thin
//    things show as before; a dense pile stops at the light that reaches it. (Emission and absorption mixed evenly along the sight; it is also
//    what weighted blended transparency comes to with even weights: aquarium/handover/wip/jellies/look3-gel.md, 2.1.)
// 2. The colour, from how dense the pile is: thin, the lamp's own hue (Hue.x); dense, nearly white (Hue.y), by (1 - a)^Hue.z. It pales as a
//    camera's picture of a coloured light does, each colour by its own power (the lamp's hue to the power of what is left of it), so a blue goes
//    through azure to white, its green ahead of its red. Mixed with white instead, red and green rise together and the gel is lavender: a tint
//    laid on the animal, where the other is light in it (1 Jan, both drawn). Film.z: a pile in dim light is taken as that much thinner, as a camera
//    does it. At 0 a pile of dim animals is grey-cream; at 1 a dim or far animal keeps the lamp's blue all through, which sharp was a flat blue
//    disc (stage 1) and is right now that the far ones are soft (stage 3: 1). Hue.z is 8 since then (1.7 until): arm middles, folds, margin and
//    bowl of a well-lit animal are near white and the blue is left to the thin gel, as in the owner's picture, whose animal is near white.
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
float3 lamp = max(Tint.rgb, 0.004);
float top = max(lamp.r, max(lamp.g, lamp.b)), lt = 0.5 * log(top);
float3 hue = max(lamp * (1.0 / top), 0.04);                                                       // no lamp purer than the scene's own blue: the blue-green end has next to no red, and stayed a hard teal all the way up
float3 lh = float3(log(hue.r) + lt, log(hue.g) + lt, log(hue.b) + lt), wc = Warm.rgb * pow(hue, Pale.z);
const float2 ring[8] = { float2(0.2349, 0.0855), float2(-0.2855, 0.3256), float2(-0.2582, -0.4958), float2(0.6575, -0.0721),
                         float2(-0.1939, 0.7245), float2(-0.6688, -0.4901), float2(0.7600, -0.4846), float2(0.1893, 0.9496) };
float4 bc = GetSceneTextureBufferSize(PPI_PostProcessInput0), bz = GetSceneTextureBufferSize(PPI_SceneDepth);
float2 uc = GetDefaultSceneTextureUV(Parameters, PPI_PostProcessInput0), uz = GetDefaultSceneTextureUV(Parameters, PPI_SceneDepth);
float R = max(0.5 * Lens.y * GetSceneTextureViewSize(PPI_PostProcessInput0).y / 2160.0, 0.01);
float sharp = 1.0 / (Depth.y * 100.0 - Eye.x), open_ = 0.25 * Lens.x / (Px * R);
float3 v = float3(0.0, 0.0, 0.0);
for (int i = 0; i <= 16; i++) {
	float2 o = float2(0.0, 0.0);
	float3 s = Scene.rgb;
	float z = Far;
	if (i > 0) {
		o = ring[(i - 1) / 2] * (i % 2 == 1 ? R : -R);
		s = SceneTextureLookup(ClampSceneTextureUV(uc + o * float2(bc.z, bc.w), PPI_PostProcessInput0), PPI_PostProcessInput0, true).rgb;
	}
	float lit = max(s.r, 0.0), warm = max(s.b, 0.0);
	if (lit + warm > 0.0) {
		if (i > 0) z = CalcSceneDepth(ClampSceneTextureUV(uz + o * float2(bz.z, bz.w), PPI_SceneDepth));
		float rr = z + Eye.x > 0.8 * Wall ? 0.0 : min(open_ * max(sharp - 1.0 / max(z, 1.0), 0.0), 1.0), x = 16.0 * rr * rr;   // nothing there but the water's wall: a speck, which stays a point
		float w = (i > 0 ? saturate(0.5 * x - float((i - 1) / 2)) : 1.0) / (1.0 + x);
		if (w > 0.0) {
			float depth = max(s.g, 0.0), t = 1.25 * depth, a = 1.0 - exp(-t), k = t > 0.0001 ? a / t : 1.0;
			float dim = t > 0.0001 ? min(1.25 * (lit + warm) / t, 1.0) : 1.0;                      // the light that reaches this pile, at most 1
			float sat = Hue.y + (Hue.x - Hue.y) * pow(max(1.0 - a * pow(max(dim, 0.0001), Film.z), 0.0), Hue.z);
			v = v + (exp(lh * sat) * ((1.0 + (Hue.w - 1.0) * sat) * lit) + wc * warm) * (k * w);
		}
	}
}
v = v * (1.25 * Film.x);
v = v * pow(1.0 + pow(v, Film.y), -1.0 / Film.y);
float3 e = pow(v, 1.0 / 2.1);
float g = frac(52.9829189 * frac(dot(floor(Pixel), float2(0.06711056, 0.00583715)))) - 0.5;
e = saturate(e + g * (Grain / 255.0));
return float3(e.r <= 0.04045 ? e.r / 12.92 : pow((e.r + 0.055) / 1.055, 2.4), e.g <= 0.04045 ? e.g / 12.92 : pow((e.g + 0.055) / 1.055, 2.4),
              e.b <= 0.04045 ? e.b / 12.92 : pow((e.b + 0.055) / 1.055, 2.4));
