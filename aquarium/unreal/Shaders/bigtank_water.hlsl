// The big tank's water as a volume in the engine's fog, whose one extinction is the clearest colour's: the light scattered at distance d is dimmed
// here by the rest of its colour's loss over d, which makes three extinctions exact. Inputs: WP, Cam, Fwd, Near.
// Its light has two parts (BT_SHARE: the first's share): what has been scattered many times and comes from all round, by sight line (bt.veil), which
// nothing shades, and which is stronger (BT_BEHIND) behind the spots, where the blue flood is, so that what stands in the water is darker than the water behind it; and the lamps' own light scattered once (Albedo, lit by the engine through the lamps' light function), which has shafts, falls with
// depth as the light on things does (BT_FALL), and is shaded by every animal: the dark under a manta is this.
float path = bt.path(WP, Cam, Fwd, Near);
float3 extra = bt.tint(path);
float2 fall = float2(@BT_FALL@);
float depth = max(@BT_DEEP@ - WP.z * 0.01, 0.0);
Albedo = saturate(float3(@BT_BEAM@) * extra * fall.x * exp(-fall.y * depth));
return bt.veil(normalize(WP - Cam)) * float3(@BT_LOSS@) * extra * (@BT_SHARE@ * lerp(float3(@BT_BEHIND@), 1.0, bt.front(WP.x * 0.01)));
