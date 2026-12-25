// The water as a volume in the engine's fog (one extinction for all colours): light scattered at distance d is dimmed
// here by the extra loss of its colour over d, which makes the result exact for three extinctions.
// Inputs: WP, Cam, Fwd, Near, SunColor, SeaWake. Returns the scattered daylight (rgb per metre); albedo for the sun's shafts in Albedo.
float path = aq.water_path(WP, Cam, Fwd, Near);
float3 extra = exp(-(float3(@SIGMA@) - @SIGMA_FOG@) * path);
float3 dir = normalize(WP - Cam);
float depth = max(@SURFACE_M@ - WP.z * 0.01, 0);
// the beams of a low, red sun are gold: water alone would have taken all the red out of them. It fades within a few metres; none of it at noon or by the moon
float3 beam = float3(@SHAFT_ALBEDO@) + float3(0.9, 0.0, -0.35) * exp(-0.35 * path) * saturate(SunColor.r - SunColor.b - 0.153);
Albedo = saturate(beam * exp(-depth * float3(0.42, 0.34, 0.32)) * extra);
// under a boat the water stands in its shade: that is most of how solid it looks from below. (Its gap in the sun's shafts is the engine's own shadow.)
FSMBoat boat = SMWakeBoat(SeaWake);
float shade = 0;
if (boat.Here > 0) {
	float2 at = SMWakeLocal(boat, WP.xy * 0.01);
	shade = max(abs(at.x) - 1.5, abs(at.y)) < 4.0 ? SMHullShade(at, depth) : 0;
}
return aq.veil(dir) * float3(@SIGMA@) * extra * (1 - 0.6 * shade);
