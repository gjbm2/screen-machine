// A sardine's look, whole: no lamp shines on it, no shadow, no texture. The flank is a flat mirror of the water's own light, so how bright it is follows from
// where the fish heads and how it banks: neighbours that lie alike are alike, and a patch that rolls lights up or goes dark together.
// Inputs: V (unit, to the eye), Path (metres of water before it), Up, Side (unit: the fish's back, and this slice's right, in the world),
// Skin (s 0 nose..1 tail, height 0 belly..1 back, across 0 left..1 right, 1 on a fin), Seed 0..1, Shade 0..1 (how much of the light from above its school keeps off it).
float h = Skin.y * 2 - 1, across = Skin.z * 2 - 1, own = frac(Seed * 7.31) - 0.5;
// the plates that make the silver stand upright inside a rounded side: the mirror is flatter than the fish
float3 plane = normalize(Side * (across < 0 ? -1 : 1) + Up * (h * @OF_CURVE@ + own * @OF_TILT@));
float3 round_ = normalize(Side * (across * 1.8 + @OF_LOBE@ * Skin.w * (dot(V, Side) < 0 ? -1 : 1)) + Up * h * (1 - @OF_LOBE@ * Skin.w) + V * 0.001);      // the last: at the middle of a fin there is no outwards. A tail is one sheet, not a round body: its two lobes see much the same light
float3 r = reflect(-V, plane);
// a fish seen from its end is a mirror at a glancing angle: it gives back nearly all of the water behind it, which its school keeps no light off unless it is deep inside
float end = pow(1 - abs(dot(V, plane)), 3), Keeps = Shade * lerp(1, smoothstep(0.25, 0.85, Shade), end);
float below = 1 - Keeps * smoothstep(-0.9, 0.5, r.z);
float3 silver = FISH_ROOM(r) * below * lerp(@OF_SILVER@ * (0.85 + 0.30 * Seed), 0.95, end);
// a flash is the sun and the bright sky themselves in the mirror: silver, not the water's colour (what lies between it and the eye still takes its share below)
silver = lerp(silver, dot(silver, float3(0.2126, 0.7152, 0.0722)) * float3(1.10, 0.98, 0.92), @OF_WHITE@ * smoothstep(0.20, 0.75, r.z));
float3 dull = FISH_FALLS(round_) * (1 - Shade * (0.55 + 0.45 * round_.z));
// the dark back with its edge a third of the way down, the pale belly, the dusky snout
float over = @OF_OVER@ * min(fwidth(h), 1.2);      // how much of the body one pixel takes in from top to bottom: the back's edge is spread over it, or a back thinner than a pixel is a row of dots
float back = smoothstep(@OF_EDGE@ - 0.10 - over, @OF_EDGE@ + 0.14 + over, h + 0.5 * saturate(0.10 - Skin.x) * 4), belly = smoothstep(-0.62, -0.95, h);
float3 c = lerp(silver, dull * float3(@OF_BELLY@), belly * 0.7);
c = lerp(c, dull * float3(@OF_BACK@), back);
// the marks of the few that come close: the eye in its pale ring, the gill cover's edge, the row of dark spots along the upper side
float close = smoothstep(4.5, 2.0, Path) * (1 - Skin.w), eye = length((float2(Skin.x, h) - float2(0.062, 0.22)) * float2(1, 0.045));
c = lerp(c, dull * 0.75, close * 0.8 * smoothstep(0.025, 0.021, eye));
c *= 1 - lerp(0.6, 0.92, close) * smoothstep(0.0165, 0.0125, eye);
c *= 1 - 0.55 * close * smoothstep(0.011, 0.004, abs(Skin.x - 0.178 - 0.034 * (1 - h * h))) * smoothstep(0.75, 0.5, h);
float spot = (Skin.x - 0.25) / 0.058, nth = floor(spot), dark = frac(nth * 0.754878 + Seed * 9.7);
c *= 1 - close * step(0, nth) * step(nth, 8) * saturate(1.3 * dark - 0.1) * 0.7 * smoothstep(0.011, 0.006, length(float2((spot - nth - 0.5) * 0.058, (h - 0.36 - 0.08 * dark) * 0.045)));
// fins let a little of the water behind through; the rest is rays, dusky as the back. (More of the water, and inside a school each tail was a hole with the sea in it.)
float3 fin = (FISH_BEHIND(-V) * 0.26 + dull * float3(0.07, 0.13, 0.14)) * (1 - 0.6 * Shade) * (0.86 + 0.14 * sin(h * 38));
c = lerp(c, fin, Skin.w);
// (0 where every pixel is drawn: fwidth works in twos, and leaves a dotted line.) the last pixel of a flank is part fish, part what lies behind it: said here, for where one fish has just swum clear of another the engine has no earlier pictures to mix
float3 aside = V - cross(Side, Up) * dot(V, cross(Side, Up));
float rim = abs(dot(round_, aside)) / max(length(aside), 0.3);
c = lerp(c, FISH_BEHIND(-V) * 0.8 * (1 - 0.8 * Keeps), @OF_RIM@ * (1 - Skin.w) * (1 - saturate(rim / max(1.5 * fwidth(rim), 1e-4))));
return FISH_SEEN(c, -V, Path);
