// A sardine's look, whole: no lamp shines on it, no shadow, no texture. The flank is a flat mirror of the water's own light, so how bright it is follows from
// where the fish heads and how it banks: neighbours that lie alike are alike, and a patch that rolls lights up or goes dark together.
// Inputs: V (unit, to the eye), Path (metres of water before it), Up, Side (unit: the fish's back, and this slice's right, in the world),
// Skin (s 0 nose..1 tail, height 0 belly..1 back, across 0 left..1 right, 1 on a fin), Seed 0..1, Shade 0..1 (how much of the light from above its school keeps off it).
float h = Skin.y * 2 - 1, across = Skin.z * 2 - 1, own = frac(Seed * 7.31) - 0.5;
// the plates that make the silver stand upright inside a rounded side: the mirror is flatter than the fish
float3 plane = normalize(Side * (across < 0 ? -1 : 1) + Up * (h * @OF_CURVE@ + own * @OF_TILT@));
float3 round_ = normalize(Side * across * 1.8 + Up * h + V * 0.001);      // the last: at the middle of a fin there is no outwards
float3 r = reflect(-V, plane);
float below = 1 - Shade * smoothstep(-0.9, 0.5, r.z);
float3 silver = FISH_ROOM(r) * below * (@OF_SILVER@ * (0.85 + 0.30 * Seed));
float3 dull = FISH_FALLS(round_) * (1 - Shade * (0.55 + 0.45 * round_.z));
// the dark back with its edge a third of the way down, the pale belly, the dusky snout
float back = smoothstep(@OF_EDGE@ - 0.10, @OF_EDGE@ + 0.14, h + 0.5 * saturate(0.10 - Skin.x) * 4), belly = smoothstep(-0.62, -0.95, h);
float3 c = lerp(silver, dull * float3(@OF_BELLY@), belly * 0.7);
c = lerp(c, dull * float3(@OF_BACK@), back);
// the eye, for the few that come close
float2 e = (float2(Skin.x, h) - float2(0.062, 0.22)) * float2(1, 0.045);
c *= 1 - 0.85 * smoothstep(0.024, 0.015, length(e));
// fins let the water behind through
c = lerp(c, FISH_BEHIND(-V) * 0.55 * (1 - 0.6 * Shade), Skin.w);
return FISH_SEEN(c, -V, Path);
