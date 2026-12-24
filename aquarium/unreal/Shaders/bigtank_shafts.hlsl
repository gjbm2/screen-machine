// The shafts of the lamps' light in the water, on one sheet just behind the glass that adds light (M_BigTankShafts). Every ray of the lamps lies in a
// plane through the eye that holds the light's direction, so in the picture the shafts fan from the point the light comes from: a sight line is in
// a shaft or in a gap for its whole length, and nothing averages away (the fog's own copy of the lamps, crossed by a sight line many times, showed
// none: 1.015). How bright one is, is walked along the sight line through
// the water as far as what is seen there (an animal in front cuts it short): under the lamps' pools and their front zone (bt.lamps, bt.front: the
// same that light the sand), less with depth, and through the water's loss on the way back.
// Inputs: WP, Cam, Fwd, Near, Time, Depth (the scene's, cm along Fwd), Sv (the pixel), Frame (0..7).
// BT_SHAFT: strength (0: none), how far in the walk goes (m), (not read), what a metre of depth takes from them.
// BT_SHAFT_FROM: where in the picture they fan from: up, ahead and a little to one side, so that they lean and open downwards as light from
// lamps over the water does (the lamps' own direction, BT_TO_LAMP, is behind the eye: from there they would stand upright and close downwards).
float4 sh = float4(@BT_SHAFT@);
float2 low = float2(@BT_SHAFT_LOW@);
float3 d = normalize(WP - Cam);
float along = max(dot(d, Fwd), 1e-3);
float s0 = Near / along, s1 = min(Depth / along, s0 + sh.y * 100.0);
float3 to = float3(@BT_TO_LAMP@), from = normalize(float3(@BT_SHAFT_FROM@));
float3 u = cross(from, d);                                              // the plane through the eye that holds this sight line and the light's way
// What a shaft is: light that the surface's waves have drawn together, a curtain hanging from the bright line above it. Each such plane cuts the
// surface, a given way in (BT_CURTAIN: two rows, m), at one place y. Three things say how bright the curtain at y is, all moving:
//   stretches: where the surface is lively and under the lamps (bt.lively, which its glitter reads too) there are shafts, elsewhere none;
//   shafts: a few wide and more narrow ones with edges of their own, unlike in strength, that swell and die in 4 to 12 s and sway a hand or two;
//   rays: inside each, how the waves focus the lamps there now (bt.caustic: the same waves and clock as the net on the sand) slides and flickers
//   in 0.5 to 3 s. Each row on a clock of its own: on one, the whole pulsed every 2 s.
// (Owner, 24 Dec: "the rays through the water never move at all": slow noise drove them, 10 to 60 s to a change. Rays alone, without the shafts
// round them, moved but were wide faint glows.)
float2 rows = float2(@BT_CURTAIN@);
float ray = 0;
// Two to four groups in a window and plain water between them (real tanks; a curtain across the whole width was too much): one slow mask for both rows,
// or each fills the other's gaps
float at = Cam.y * 0.01 - (u.x * (rows.x - Cam.x * 0.01) + u.z * (@BT_DEEP@ - Cam.z * 0.01)) / max(u.y, 0.05);
float group = smoothstep(0.48, 0.66, bt.noise(float2(at * 0.42 + 71.0, Time * 0.10)));
for (int j = 0; j < 2; j++) {
	float x = j == 0 ? rows.x : rows.y;
	float y = Cam.y * 0.01 - (u.x * (x - Cam.x * 0.01) + u.z * (@BT_DEEP@ - Cam.z * 0.01)) / max(u.y, 0.05);
	y += 0.7 * (bt.noise(float2(y * 0.35 + 40.0 * j, Time * 0.17)) - 0.5);
	float2 q = float2(x, y);
	float some = smoothstep(0.22, 0.52, 0.65 * bt.lively(q, Time) + 0.35 * bt.lamps(q));
	float wide = smoothstep(0.40, 0.80, bt.noise(float2(y * 1.15 + 9.0 + 31.0 * j, Time * 0.13)));
	float thin = smoothstep(0.46, 0.80, bt.noise(float2(y * 1.9 + 3.0 + 17.0 * j, Time * 0.20)));
	float broad = group * some * max(wide, 0.8 * thin) * (0.45 + 1.1 * bt.noise(float2(y * 0.9 + 17.0, Time * 0.11 + 5.0 * j)));
	if (broad > 0.004) {
		float focus = bt.caustic(q / 0.55, 2.2, Time * (j == 0 ? 0.50 : 0.37), 0.16);
		ray += (j == 0 ? 1.0 : 0.55) * broad * (0.40 + 0.60 * smoothstep(0.50, 1.70, focus));
	}
}
float2 fall = float2(@BT_FALL@);
float jit = frac(52.9829189 * frac(dot(Sv + Frame * float2(47.0, 17.0), float2(0.06711056, 0.00583715))));
float len = max(s1 - s0, 0.0) * 0.01;
// Not over what stands in front of the far water (BT_SHAFT_OVER: how far off, m, a thing starts to have shafts before it, and has all of them). The
// shafts keep their place in the picture whatever is behind them, so over a far animal they ran on from the water beside it, as if through it. In
// photographs of real tanks they stand behind what is near
float2 over = float2(@BT_SHAFT_OVER@);
ray *= smoothstep(over.x, over.y, (Depth / along - s0) * 0.01);
// strongest close under the surface, nothing from two thirds of the way down the picture (BT_SHAFT_DOWN: the sight line's rise where they are gone, and
// where they are whole)
float2 down = float2(@BT_SHAFT_DOWN@);
ray *= smoothstep(down.x, down.y, d.z);
float3 sum = 0;
for (int i = 0; i < 5; i++) {
	float t = (i + jit) / 5.0;
	float3 p = (Cam + d * lerp(s0, s1, t)) * 0.01;
	float depth = max(@BT_DEEP@ - p.z, 0.0);
	float2 q = p.xy + to.xy * (depth / to.z);
	float lit = bt.front(q.x) * (0.30 + 1.5 * bt.lamps(q)) * fall.x * exp(-(fall.y + sh.w) * depth);
	lit *= smoothstep(low.x, low.x + low.y, p.z);                       // and they are gone before the floor: BT_SHAFT_LOW, the floor and how far above it
	sum += lit * exp(-float3(@BT_LOSS@) * (len * t));
}
return float3(@BT_BEAM@) * sum * (len / 5.0 * ray * sh.x);
