// The light a jellyfish gives off at one point of one of its sheets: only ever added to what is there. Edge on a sheet adds up along the line of
// sight, no further than about five times: pow(facing^4 + cap^4, -1/4) is 1 / max(facing, cap) without its corner.
// Inputs: N, Tell (jellies_place), UV0, UV1, WP, Eye, DrawTex, Tint Body Glow Green (MPC_Jellies), the material's vectors (aq_jellies.py).
int part = int(UV1.x + 0.5);
float3 look = normalize(Eye - WP), nn = normalize(N);
float turned = dot(nn, look), face = abs(turned), u = UV0.x, light = 0.0, white = 0.0;
// the lamp's colour as this animal scatters it, and how far each part goes on from there towards white
float3 lamp = Tint.rgb * Hue.rgb;
float3 to_lamp = float3(-0.2506, -0.3509, 0.9023);                                             // up, to the left, a little in front
float lit = dot(nn, to_lamp);
// the outline of a sheet, and of an open edge, softened over one pixel
float outline = saturate(face / max(fwidth(face), 0.0001));
float face4 = face * face * face * face;
float3 more = float3(0.0, 0.0, 0.0);
if (part == 0) {
	float gel = Form.x * pow(max(1.0 - pow(u, 2.4), 0.0), 0.8) + Form.y, u4 = u * u * u * u;
	float edge = 0.10 + 0.5 * u4 * u4 * u4 * u * u, k = Body * outline * pow(face4 + 0.0016, -0.25) * (1.0 + 0.45 * lit);
	light = k * (Power.x * (2.2 * gel + 0.05) + Power.y * edge);
	white = k * 0.08 * Power.y * edge;
} else if (part == 1) {
	float4 d = Texture2DSample(DrawTex, DrawTexSampler, float2(UV0.y + 0.25 * floor(Tell.w * 4.0) * Draw.w, u));
	float k = outline * pow(face4 + 0.0061, -0.25) * (1.0 + 0.2 * lit);
	float line_ = Power.z * (d.r + Draw.x * d.b), ring = Power.w * d.g;
	light = k * (Body * Power.x * 0.22 + line_ + ring);
	white = k * (0.12 * line_ + 0.42 * ring);
	more = Own.rgb * (Green * k * Draw.y * d.g);
} else if (part == 2) {
	float v = UV0.y * 2.0 - 1.0, k = Body * Tell.y * exp(-4.0 * v * v) * Power2.x * (1.0 - (1.0 - Strand.w) * u);
	light = k;
	white = 0.11 * k;
} else if (part == 3) {
	float v = abs(UV0.y * 2.0 - 1.0), v2 = v * v, v4 = v2 * v2;
	float k = (0.30 + 0.9 * exp(-v2 * 59.0) + 0.9 * v4 * v4 * v) * saturate(1.15 - 0.75 * u) * saturate(u * 20.0) * saturate((1.0 - u) * 7.0);
	k = k * Body * Power2.y * outline * pow(face4 + 0.0039, -0.25) * saturate((1.0 - v) / max(fwidth(v), 0.0001));
	light = k;
	white = 0.09 * k;
} else if (part == 4) {
	// the rim: a thin bright line; the crystal jelly's is broken into dashes that glow green by themselves. Far off the drawing blurs them into one.
	float v = UV0.x * 2.0 - 1.0, k = Tell.y * exp(-4.0 * v * v);
	light = Body * k * Rim.y;
	white = 0.12 * light;
	more = Own.rgb * (Green * k * Rim.z * Texture2DSample(DrawTex, DrawTexSampler, float2(UV0.y, 0.995)).g);
} else {
	float k = (0.35 + 0.9 * pow(u, 6.0)) * saturate(u * 8.0) * Body * Power2.z * outline * pow(face4 + 0.0039, -0.25) * saturate((1.0 - u) / max(fwidth(u), 0.0001));
	light = k;
	white = 0.10 * k;
}
return (lamp * (light - white) + float3(0.95, 1.25, 1.0) * (white * max(Tint.b, max(Tint.r, Tint.g))) + more) * (Tell.x * Glow);
