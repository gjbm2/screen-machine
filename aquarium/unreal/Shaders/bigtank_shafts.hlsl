// The shafts of the lamps' light in the water, on one sheet just behind the glass that adds light (M_BigTankShafts). Every ray of the lamps lies in a
// plane through the eye that holds the light's direction, so in the picture the shafts fan from the point the light comes from: a sight line is in
// a shaft or in a gap for its whole length, and nothing averages away (the fog's own copy of the lamps, crossed by a sight line many times, showed
// none: 1.015). Which angles are shafts changes slowly (they sway, they do not flicker). How bright one is, is walked along the sight line through
// the water as far as what is seen there (an animal in front cuts it short): under the lamps' pools and their front zone (bt.lamps, bt.front: the
// same that light the sand), less with depth, and through the water's loss on the way back.
// Inputs: WP, Cam, Fwd, Near, Time, Depth (the scene's, cm along Fwd), Sv (the pixel), Frame (0..7).
// BT_SHAFT: strength (0: none), how far in the walk goes (m), the broad shafts a radian, what a metre of depth takes from them.
// BT_SHAFT_FROM: where in the picture they fan from: up, ahead and a little to one side, so that they lean and open downwards as light from
// lamps over the water does (the lamps' own direction, BT_TO_LAMP, is behind the eye: from there they would stand upright and close downwards).
float4 sh = float4(@BT_SHAFT@);
float2 low = float2(@BT_SHAFT_LOW@);
float3 d = normalize(WP - Cam);
float along = max(dot(d, Fwd), 1e-3);
float s0 = Near / along, s1 = min(Depth / along, s0 + sh.y * 100.0);
float3 to = float3(@BT_TO_LAMP@), from = normalize(float3(@BT_SHAFT_FROM@));
float3 u = normalize(cross(from, float3(1, 0, 0))), v = cross(from, u);
float a = atan2(dot(d, u), -dot(d, v));
// Shafts of unlike width, spacing and strength, with stretches of none (live, 24 Dec: they read as evenly spaced streaks): where they stand is
// pushed about by a slow, wide noise, a few broad ones and more narrow ones are laid over one another, each stretch has its own strength, and a
// wider noise still leaves gaps. Each is made of finer rays that come and go inside it
float k = a * sh.z;
float w = k + 2.6 * (bt.noise(float2(k * 0.27 + 3.0, Time * 0.020)) - 0.5);
float gaps = smoothstep(0.30, 0.58, bt.noise(float2(k * 0.19 + 31.0, Time * 0.015)));
float wide = smoothstep(0.42, 0.72, bt.noise(float2(w * 0.43 + 9.0, Time * 0.030)));
float thin = smoothstep(0.50, 0.80, bt.noise(float2(w * 1.9, Time * 0.050)));
float broad = gaps * max(wide, 0.7 * thin) * (0.40 + 1.2 * bt.noise(float2(w * 0.61 + 17.0, Time * 0.025)));
float fine = bt.noise(float2(w * 2.9 + 11.0, Time * 0.07 + 3.0)) * 0.6 + bt.noise(float2(w * 7.3 + 5.0, Time * 0.10 + 9.0)) * 0.4;
float ray = broad * (0.30 + 0.70 * smoothstep(0.30, 0.72, fine));
float2 fall = float2(@BT_FALL@);
float jit = frac(52.9829189 * frac(dot(Sv + Frame * float2(47.0, 17.0), float2(0.06711056, 0.00583715))));
float len = max(s1 - s0, 0.0) * 0.01;
// Not over what stands in front of the far water (BT_SHAFT_OVER: how far off, m, a thing starts to have shafts before it, and has all of them). The
// shafts keep their place in the picture whatever is behind them, so over a far animal they ran on from the water beside it, as if through it. In
// photographs of real tanks they stand behind what is near
float2 over = float2(@BT_SHAFT_OVER@);
ray *= smoothstep(over.x, over.y, (Depth / along - s0) * 0.01);
float3 sum = 0;
for (int i = 0; i < 8; i++) {
	float t = (i + jit) / 8.0;
	float3 p = (Cam + d * lerp(s0, s1, t)) * 0.01;
	float depth = max(@BT_DEEP@ - p.z, 0.0);
	float2 q = p.xy + to.xy * (depth / to.z);
	float lit = bt.front(q.x) * (0.30 + 1.5 * bt.lamps(q)) * fall.x * exp(-(fall.y + sh.w) * depth);
	lit *= smoothstep(low.x, low.x + low.y, p.z);                       // and they are gone before the floor: BT_SHAFT_LOW, the floor and how far above it
	sum += lit * exp(-float3(@BT_LOSS@) * (len * t));
}
return float3(@BT_BEAM@) * sum * (len / 8.0 * ray * sh.x);
