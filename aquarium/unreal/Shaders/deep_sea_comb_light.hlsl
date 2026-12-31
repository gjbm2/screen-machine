// A comb jelly's light (it only adds): the clear shell shows at its rim, where one looks through most of it; the eight comb rows break the lamps' light
// into colours that run down them as bands with the beat (the record's phase, amp, and each pair's own beat x0..x3); the gut's pale dots.
// Inputs: WP, Cam (cm), N (the shell's normal, world), Part (0 shell, 1 row, 2 dot), UV1 (u turns, v), UV2 (a dot's corner), Phase, Amp, X (x0..x3),
// Lamps, Gain. Follows deep_sea_water.hlsl. Returns emissive colour.
DSW w;
float3 p = w.scene(WP);
float3 v = normalize(Cam - WP);
float path = w.beyond(WP, Cam);
float3 light = w.arrive(p) / 3.14159265 * Gain * Lamps * w.tint(2.0 * path);
float c = abs(dot(normalize(N), v));
int part = int(Part + 0.5);
if (part == 2) {
	float r = saturate(1.0 - dot(UV2, UV2));
	return light * 0.22 * r * r * float3(1.0, 0.92, 0.85);
}
if (part == 0)
	return light * (0.05 + 0.30 * pow(1.0 - c, 3.0)) * float3(0.92, 0.97, 1.0);      // round 4: 0.025 inside left only the rim, a ring
int k = int(frac(UV1.x) * 4.0) % 4;
float beat = k == 0 ? X.x : (k == 1 ? X.y : (k == 2 ? X.z : X.w));
float band = 0.5 + 0.5 * sin(6.28318530718 * (Phase - UV1.y * 7.0));
float hue = frac(band * 0.35 + (1.0 - c) * 1.3 + UV1.y * 0.4);
float3 spectrum = saturate(abs(frac(hue + float3(0.0, 0.667, 0.333)) * 6.0 - 3.0) - 1.0);
float strength = band * saturate(Amp * 1.2 + abs(beat) * 0.3);
// round 4 (engine), beside the photographs of comb jellies in lamplight (references/photos_set.jpg 1, 5): the rows are the brightest thing, a
// continuous pale line each (the plates scatter the lamp white even where they make no colour), the rainbow running along them on the beat.
// The rows were the spectrum alone, a third of the light in each channel, fainter than the rim: the animal read as a flat ring.
return light * (0.55 * float3(0.80, 0.92, 1.0) * (0.6 + 0.4 * strength) + 0.9 * spectrum * (0.15 + 0.85 * strength));
