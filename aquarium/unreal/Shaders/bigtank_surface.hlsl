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
float away = smoothstep(15.0, min(@BT_BACK@, 30.0), q.x), keep = (1.0 - away) * (1.0 - away);
// calm stretches and ruffled ones, and a chop across the swell, so that the waves' sum is not seen to repeat
float ruffle = 0.45 + 0.55 * bt.noise(q * 0.16 + float2(Time * 0.015, 7.0)) + 0.55 * bt.lively(q, Time);        // lively: what the shafts and the net of light below read
float2 s2 = q * 1.35 + float2(-Time * 0.05, Time * 0.07);
float chop = bt.noise(s2), cx = bt.noise(s2 + e.xy) - chop, cy = bt.noise(s2 + e.yx) - chop;
// close by (from in front of the screen it comes into view 8 m in) it needs ripples of a hand's width too, or its patches are great smooth blots
float2 s3 = q * 3.6 + float2(Time * 0.16, -Time * 0.11);
float fine = bt.noise(s3);
g += float2(bt.noise(s3 + e.xy) - fine, bt.noise(s3 + e.yx) - fine) * (0.22 * (1.0 - smoothstep(9.0, 15.0, q.x)));
g = (g * 4.0 * ruffle + float2(sx, sy) * 1.5 + float2(cx, cy) * 0.9 * ruffle) * keep;
float3 n = normalize(float3(g, -1.0));                                  // the underside faces down
float3 r = reflect(d, n);
r.z = -abs(r.z);
float zone = bt.front(q.x), dim = lerp(@BT_DIM@, 1.0, zone);
// what the mirror shows: the mirrored line goes down to the back wall. Lying flat it shows the wall just under the surface, which is the brightest
// water there is, so the surface and the wall meet without a line; a ripple that leans shows the wall lower down, or the dark of the floor
float drop = -r.z / max(r.x, 0.05);
float met = @BT_DEEP@ - drop * max(@BT_BACK@ - q.x, 0.0);
float3 mirror = bt.veil(float3(1.0, d.y / max(d.x, 0.2), (met - Cam.z * 0.01) / (@BT_BACK@ + Near * 0.01))) * (lerp(0.85, 1.0, away) * lerp(1.0, @BT_WALL@, 0.5 + 0.5 * away) * lerp(float3(@BT_BEHIND@), 1.0, zone));   // the wall's own share (BT_WALL): all of it where the two meet
float lean = dot(-d, n);                                                // how square to the eye the water's skin is here: 0.19 when flat
float lamps = bt.lamps(q) * lerp(0.55, 1.0, zone);                      // the pools under the lamps: the shafts and the light on the sand hang from these
float flat = max(d.z, 0.0), tip = lean - max(flat - 0.19, 0.0) * 0.9;     // how much squarer than lying flat: from close by every ripple is squarer
float through = smoothstep(0.26, 0.55, tip);
float glow = 0.35 + 0.65 * smoothstep(0.10, 0.34, tip);
// Snell's window: within 48.6 degrees of straight up (lean over 0.66) the room above shows through, bright; outside it the skin is a mirror. From
// in front of the screen, 3.4 m down and 8 m from the nearest surface in view, a sight line is 70 degrees off it: only a steep ripple gets there
float window = smoothstep(0.60, 0.70, lean);
// the lamps through a leaning ripple and Snell's window are light over white: four times what they were and a little whiter, so that HDR has a surface
// to open (about 2.5x SDR white at the shared exposure -0.75; platform/look/hdr-big-tank-jellies.md, 25 Dec). The dim glow between them stays as it was
float3 tint = lerp(float3(0.20, 0.62, 1.0), float3(0.42, 0.86, 1.0), zone);
float3 hot = lerp(tint, float3(0.80, 0.95, 1.0), 0.5);
float3 lit = (tint * (lamps * 0.9 * glow + 0.6 * through * dim) + hot * 4.0 * (lamps * 3.4 * through + 3.0 * window)) * keep;
return (mirror + lit) * bt.tint(path);
