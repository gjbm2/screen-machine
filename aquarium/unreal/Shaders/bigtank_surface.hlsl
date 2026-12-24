// The underside of the surface, a band along the top of the picture, 14 to 22 m off and seen from 8 to 12 degrees below: at that angle water is a
// mirror of the deep below it, bent by the ripples, and the lamps show through only where a ripple leans far enough towards the eye. So: a dark,
// moving mirror, and broken bright patches under the lamps. The ripples are the caustics' own waves made steeper, on a slow swell. The spots over
// the front are above the picture; what shows is the flood's lamps behind them, bluer and weaker (bt.front).
// Inputs: WP, Cam, Fwd, Near, Time.
float path = bt.path(WP, Cam, Fwd, Near);
float2 q = WP.xy * 0.01;
float3 d = normalize(WP - Cam);
float2 g = 0;
#define WAVE(kx, ky, a, w, ph) g += float2(kx, ky) * (a * cos(kx * q.x + ky * q.y - w * Time + ph));
@BT_WAVES@
#undef WAVE
float2 e = float2(0.35, 0.0);
float2 s1 = q * 0.45 + float2(Time * 0.06, -Time * 0.04);
float swell = bt.noise(s1), sx = bt.noise(s1 + e.xy) - swell, sy = bt.noise(s1 + e.yx) - swell;
// towards the back wall the ripples flatten and the lamps' patches go out: the surface runs away into the water's colour and meets the wall with
// nothing to see (live, 24 Dec: its pattern ended in a ruled line across the window)
float away = smoothstep(15.0, @BT_BACK@, q.x), keep = (1.0 - away) * (1.0 - away);
g = (g * 4.0 + float2(sx, sy) * 1.5) * keep;
float3 n = normalize(float3(g, -1.0));                                  // the underside faces down
float3 r = reflect(d, n);
r.z = -abs(r.z);
float zone = bt.front(q.x), dim = lerp(@BT_DIM@, 1.0, zone);
// what the mirror shows: the mirrored line goes down to the back wall. Lying flat it shows the wall just under the surface, which is the brightest
// water there is, so the surface and the wall meet without a line; a ripple that leans shows the wall lower down, or the dark of the floor
float drop = -r.z / max(r.x, 0.05);
float met = @BT_DEEP@ - drop * max(@BT_BACK@ - q.x, 0.0);
float3 mirror = bt.veil(float3(1.0, d.y / max(d.x, 0.2), (met - Cam.z * 0.01) / (@BT_BACK@ + Near * 0.01))) * (lerp(0.85, 1.0, away) * lerp(float3(@BT_BEHIND@), 1.0, zone));
float lean = dot(-d, n);                                                // how square to the eye the water's skin is here: 0.19 when flat
float lamps = bt.lamps(q) * lerp(0.55, 1.0, zone);                      // the pools under the lamps: the shafts and the light on the sand hang from these
float through = smoothstep(0.26, 0.55, lean);
float glow = 0.35 + 0.65 * smoothstep(0.10, 0.34, lean);
float3 lit = lerp(float3(0.20, 0.62, 1.0), float3(0.42, 0.86, 1.0), zone) * ((lamps * (1.3 * glow + 5.0 * through) + 0.8 * through * dim) * keep);
return (mirror + lit) * bt.tint(path);
