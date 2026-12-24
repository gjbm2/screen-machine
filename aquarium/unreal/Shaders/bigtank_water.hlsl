// The big tank's water as a volume in the engine's fog, whose one extinction is the clearest colour's: the light scattered at distance d is dimmed
// here by the rest of its colour's loss over d, which makes three extinctions exact. Inputs: WP, Cam, Fwd, Near, Time.
// Its light has two parts (BT_SHARE: the first's share): what has been scattered many times and comes from all round, by sight line (bt.veil), which
// nothing shades, and which is stronger (BT_BEHIND) behind the spots, where the blue flood is, so that what stands in the water is darker than the water behind it; and the lamps' own light scattered once (Albedo, lit by the engine through the lamps' light function), which has shafts, falls with
// depth as the light on things does (BT_FALL), and is shaded by every animal: the dark under a manta is this.
float path = bt.path(WP, Cam, Fwd, Near);
float3 extra = bt.tint(path);
float2 fall = float2(@BT_FALL@);
float depth = max(@BT_DEEP@ - WP.z * 0.01, 0.0);
Albedo = saturate(float3(@BT_BEAM@) * extra * fall.x * exp(-fall.y * depth));
// The haze carries the light (BT_HAZE): bright up by the lamps and under their pools, dim by the floor, and drifting in faint wide patches, as fine
// stuff hangs in a tank. An even haze is a grey sheet over everything
float4 hz = float4(@BT_HAZE@);
float3 p = WP * 0.01;
float high = saturate(1.0 - depth / (@BT_DEEP@ - (@BT_FLOOR@)));
float body = lerp(hz.y, hz.x, high * high * (3.0 - 2.0 * high));
body *= 1.0 + hz.z * bt.front(p.x) * (2.0 * bt.lamps(p.xy + float2(0.3, 0.2) * depth) - 0.8) * (0.4 + 0.6 * high);
body *= 1.0 + hz.w * (bt.noise(p.xy * 0.45 + float2(p.z * 0.35, Time * 0.030)) + bt.noise(p.zy * float2(1.1, 0.8) + float2(Time * 0.020, p.x * 0.5)) - 1.0);
return max(body, 0.1) * bt.veil(normalize(WP - Cam)) * float3(@BT_LOSS@) * extra * (@BT_SHARE@ * lerp(float3(@BT_BEHIND@), 1.0, bt.front(WP.x * 0.01)));
