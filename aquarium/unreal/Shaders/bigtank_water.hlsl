// The big tank's water as a volume in the engine's fog, whose one extinction is the clearest colour's: the light scattered at distance d is dimmed
// here by the rest of its colour's loss over d, which makes three extinctions exact. Inputs: WP, Cam, Fwd, Near. Albedo: for the lamps' beams.
float path = bt.path(WP, Cam, Fwd, Near);
float3 extra = bt.tint(path);
Albedo = saturate(float3(@BT_BEAM@) * extra);
return bt.veil(normalize(WP - Cam)) * float3(@BT_LOSS@) * extra;
