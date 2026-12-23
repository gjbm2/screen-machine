// A sea anemone's skin, after reef_common. Place: (ring, turn, along, the tentacle's own chance); Tell: anemone_move's (along, swelling, touched, open);
// Skin0..2: column, disc and feet, tentacle, tip of the three colour forms; Form: which. N: the normal, from the vertex.
int f = (int)round(clamp(Form, 0, 2));
float3 column = f == 0 ? Column0.rgb : f == 1 ? Column1.rgb : Column2.rgb, foot = f == 0 ? Foot0.rgb : f == 1 ? Foot1.rgb : Foot2.rgb;
float3 shaft = f == 0 ? Shaft0.rgb : f == 1 ? Shaft1.rgb : Shaft2.rgb, tip = f == 0 ? Tip0.rgb : f == 1 ? Tip1.rgb : Tip2.rgb;
// no two are the same colour: lightness first, then a little of the hue
float3 self = (0.80 + 0.36 * frac(Seed * 77.3)) * (1.0 + (frac(Seed * float3(91.3, 37.1, 59.9)) - 0.5) * float3(0.34, 0.20, 0.34));
column *= self; foot *= self; shaft *= self; tip *= 0.5 + 0.5 * self;
float ring = Place.x, turn = Place.y, own = Place.w, u = Tell.x, open = saturate(Tell.w);
bool body = Place.z < -0.5;
float3 nrm = normalize(N);
float4 noise = NoiseTex.Sample(NoiseTexSampler, float2(turn * 0.4775, ring * 0.55 + Seed)), fine = NoiseTex.Sample(NoiseTexSampler, float2(turn * 1.9099, ring * 0.6 + own * 7.0));
float3 base, sss;
float ao, rough, spec;
if (body && ring < 1.0) {
	// the column: wrinkled lengthwise, the more so half shut, with rows of pale warts towards the rim
	float crease = NoiseTex.Sample(NoiseTexSampler, float2(turn * 3.0 / 6.2831853 * 1.0, ring * 0.05 + Seed * 3.0)).r;
	float2 cell = float2(turn * 48.0 / 6.2831853, ring * 14.0);
	float2 at = frac(cell) - 0.5;
	float wart = smoothstep(0.24, 0.12, length(at)) * step(0.60, aq.hash(floor(cell) + 3.0)) * smoothstep(0.45, 0.8, ring) * near01;
	base = column * lerp(0.62, 1.25, crease) * lerp(0.85, 1.1, noise.b);
	base = lerp(base, column * 1.6 + 0.05, wart * 0.6);
	base = lerp(base, base * 0.55 + float3(0.030, 0.026, 0.018), smoothstep(0.10, 0.0, ring));                  // dirty where it holds the rock
	ao = lerp(0.35, 1.0, smoothstep(1.0, 0.72, ring + 0.10 * open)) * lerp(0.45, 1.0, smoothstep(0.0, 0.12, ring));
	sss = column * 0.35;
	rough = 0.42; spec = 0.30;
} else if (body) {
	base = foot * lerp(0.8, 1.2, fine.a);
	ao = lerp(0.15, 0.45, open);
	sss = foot * 0.3;
	rough = 0.5; spec = 0.25;
} else {
	float bulb = saturate(Tell.y * 1.25);
	base = lerp(foot, shaft, smoothstep(0.0, 0.5, u)) * lerp(0.78, 1.22, own);
	float end = Knob.x > 1.0 ? bulb : smoothstep(Knob.y - 0.11, Knob.y - 0.02, u);
	base = lerp(base, tip * lerp(0.85, 1.15, frac(own * 7.3)), end);
	base = lerp(base, Nipple.rgb, Nipple.a * smoothstep(0.955, 0.985, u));
	base *= 1.0 - 0.25 * saturate(Tell.z);                                                                       // drawn in, the flesh is denser
	ao = lerp(lerp(0.10, 0.25, open), 1.0, smoothstep(0.0, 0.70, u));
	sss = lerp(shaft, tip, max(end, 0.25)) * lerp(0.5, 1.0, u) * Light.x;
	rough = 0.38; spec = 0.32;
}
// wet flesh: light creeps round its edges
float graze = 1 - saturate(dot(nrm, normalize(Cam - WP)));
base += base * (graze * graze * graze * 0.9 * ao);
Glow = base * Light.y * ao * aq.tint(path);
