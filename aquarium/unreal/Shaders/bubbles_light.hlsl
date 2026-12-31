// What a bubble shows. Air in water is a mirror from the side: a ray that meets it more than 49 degrees off square comes straight back, so its rim holds a
// bright ring of the surface above, its middle a small upside-down picture of the water behind. One too small to see that way gives the mean of it all.
// In a crowd light goes from bubble to bubble and the cloud turns white.
// BB_ROOM(dir, depth m): the light that comes from a direction. BB_THROUGH(colour, dir, path m): a colour as seen through that much water.
// Both are the scene's: open_water.hlsl's ow.room and ow.through, or bubbles_water.hlsl's own few numbers.
// Inputs: WP, Eye, Fwd, Near, UV0, Tell, Right, Up, Grid, Look. Returns colour already times cover; Cover = how much of what is behind it hides.
float2 q = UV0 * 2.0 - 1.0;
bool hazy = BB_PART == 2 || (BB_PART == 0 && Tell.y > 0.5);
if (!hazy) {                                                                                 // the bigger ones are never round: flattened, dented, two together
	float c = cos(-Tell.y * 6.2832), s = sin(-Tell.y * 6.2832), w = Tell.z * 0.8;
	float2 e = float2(q.x * c + q.y * s, q.y * c - q.x * s);
	e = float2(e.x * (1.0 + 0.30 * w), e.y * (1.0 + 0.75 * w * frac(Tell.y * -7.3)));
	e.x += w * 0.45 * (e.y * e.y - 0.25) * sin(-Tell.y * 40.0);
	q = float2(e.x * c - e.y * s, e.y * c + e.x * s);
}
float rr = dot(q, q), away = length(WP - Eye);
float3 I = (WP - Eye) / away;
float deep = max(Grid.z - WP.z, 0.0) * 0.01, path = max(away - Near * away / max(dot(WP - Eye, Fwd), 1e-3), 0.0) * 0.01;
// what comes off its neighbours and round inside it: measured off the owner's picture, where single bubbles are nearly as white as the surface
float3 shine = BB_ROOM(float3(0.0, 0.0, 1.0), deep) * Look.w;
float3 mean;
if (hazy) mean = BB_ROOM(I, deep) * 0.9 + shine * 0.06;                                         // haze covers most of what is painted: two looks at the water have to do
else mean = BB_ROOM(I, deep) * 0.56 + (BB_ROOM(I * 0.515 + Up * 0.857, deep) + BB_ROOM(I * 0.515 - Up * 0.857, deep) + BB_ROOM(I * 0.515 + Right * 0.857, deep) + BB_ROOM(I * 0.515 - Right * 0.857, deep)) * 0.11;
// Where bubbles stand thick the light has been through so many that no colour is left in it, and it is the brightest thing in the picture: the eye, and a camera,
// take it for white. So a crowd's light is the surface's without its colour, and keeps it longer on the way here.
float white = Tell.w * Tell.w * (3.0 - 2.0 * Tell.w);
float3 plain = float3(0.90, 0.97, 1.0) * max(shine.y, shine.z), colour = lerp(mean + shine * 0.42, lerp(shine, plain, 0.85 * white) * 0.66, Tell.w);
if (hazy) {
	white *= 0.3;                                                                                      // its air is finer and lies in the shade of the rest: it stays the water's blue-green
	colour = lerp(mean + shine * float3(0.01, 0.15, 0.19), shine * float3(0.14, 0.40, 0.45), Tell.w);
	Cover = Tell.x * (1.0 - q.x * q.x) * (1.0 - q.x * q.x) * bb.fibre(q.x, Tell.y - 1.0, Tell.z, Grid.x);
	Cover = saturate(Cover * lerp(1.0, 0.25 + 0.75 * bb.speck(q.x, Tell.y - 1.0, Tell.z), smoothstep(1400.0, 600.0, away)));
} else Cover = Tell.x * saturate(1.6 - 1.6 * rr);
if (!hazy && Tell.z > 0.0 && rr < 1.0) {
	float up = sqrt(1.0 - rr);
	float3 N = Right * q.x + Up * q.y - I * up;
	float t2 = 1.0 - 1.7769 * rr;                                                                     // what is left of the cosine inside, squared: none, all comes back
	float3 back = BB_ROOM(I + N * (2.0 * up), deep), own;
	if (t2 <= 0.0) own = back;
	else {
		float ct = sqrt(t2), rs = (1.333 * up - ct) / (1.333 * up + ct), rp = (up - 1.333 * ct) / (up + 1.333 * ct), F = 0.5 * (rs * rs + rp * rp);
		float3 in_ = I * 1.333 + N * (1.333 * up - ct);
		float3 n2 = N + in_ * (2.0 * ct);                                                             // where it leaves, and which way
		float3 on = in_ * 0.75 + n2 * (sqrt(max(1.0 - 0.5628 * (1.0 - t2), 0.0)) - 0.75 * ct);
		own = back * F + BB_ROOM(on, deep) * ((1.0 - F) * (1.0 - F));
	}
	own = own + shine * (0.09 + 0.50 * rr * rr) * (0.85 + 0.45 * dot(q, float2(0.35, 0.8)));
	colour = lerp(colour, own, Tell.z);
	Cover = lerp(Cover, saturate(Tell.x) * saturate((1.0 - rr) * 6.0), Tell.z);
}
float3 haze = BB_THROUGH(float3(0.0, 0.0, 0.0), I, path), left = BB_THROUGH(float3(1.0, 1.0, 1.0), I, path) - haze;    // the water's own light on the way, and what is left of the bubble's
left = lerp(left, float3(1.0, 1.0, 1.0) * max(left.y, left.z), 0.6 * white);
return (colour * left + haze) * Cover;
