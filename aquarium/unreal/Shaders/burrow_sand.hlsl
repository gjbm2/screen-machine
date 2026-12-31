// After sand.hlsl: the slope of the pushed sand, and the stones and shell bits round the mouth (Place.z: 0 = sand, else that stone's own number).
nrm = normalize(nrm - (normalize(Ex) * Tell.x + normalize(Ey) * Tell.y) * 0.9);
base *= lerp(1.0, 0.86, Tell.z);                                       // from below: darker, damp with silt
if (Place.z > 0.02) {
	float own = Place.z;
	float3 pale = float3(0.58, 0.52, 0.42), pink = float3(0.40, 0.29, 0.25), brown = float3(0.23, 0.17, 0.11);
	float3 stone = own > 0.72 ? pale : own > 0.45 ? lerp(pale, brown, 0.55) : own > 0.25 ? pink : brown;
	stone *= 0.70 + 0.60 * grain.g;
	stone = lerp(stone, brown * 0.7, smoothstep(0.55, 0.75, mid.a) * 0.5);
	base = lerp(stone, base, 0.25) * lerp(0.45, 1.0, cav);
	rough = 0.8; spec = 0.2;
}
