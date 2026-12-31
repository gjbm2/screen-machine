// A siphonophore's light (it only adds): stem and leaves in their own colour in the lamps' light, the bells as clear shells that show at their rim,
// the fishing threads fine and faint with brighter beads. Inputs: WP, Cam (cm), N (world), Part (0 stem, 1 bell, 2 leaf, 3 thread), VC (its colour /
// @COLOUR_MOST@), Lamps, Gain. Follows deep_sea_water.hlsl. Returns emissive colour.
DSW w;
float3 p = w.scene(WP);
float3 v = normalize(Cam - WP);
float path = w.beyond(WP, Cam);
float3 light = w.arrive(p) / 3.14159265 * Gain * Lamps * w.tint(2.0 * path);
float c = abs(dot(normalize(N), v));
int part = int(Part + 0.5);
float3 own = VC * @COLOUR_MOST@;
if (part == 1)
	return light * (0.04 + 0.45 * pow(1.0 - c, 3.0)) * float3(0.95, 0.97, 1.0);
if (part == 3)
	return light * own * 0.55;
return light * own * (part == 2 ? 0.65 + 0.35 * c : 0.5 + 0.5 * c);
