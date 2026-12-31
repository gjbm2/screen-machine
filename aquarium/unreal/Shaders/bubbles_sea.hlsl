// Plain open water behind the bubbles' test level: the same lines as `room` in tools/bubbles_film.py, its surface still (no waves pass while the picture is taken).
// After bubbles_water.hlsl. Inputs: WP, Cam, Fwd, Near and the water's four.
struct SMRipple { float at(float x, float y) { return 0.5 * sin(1.9 * x + 0.7 * y) + 0.35 * sin(-1.3 * x + 3.1 * y + 1.0) + 0.25 * sin(4.3 * x + 2.6 * y + 2.0) + 0.16 * sin(-6.7 * x + 5.2 * y + 4.0) + 0.10 * sin(9.8 * x - 7.9 * y); } };
SMRipple sr;
float3 d = normalize(WP - Cam);
if (d.z < 0.001) return bw.own(d);
float away = -Cam.z / d.z * 0.01, e = 0.02 + 0.004 * away, s = 0.035 * exp(-0.02 * away);
float2 h = Cam.xy * 0.01 + d.xy * away;
float3 n = normalize(float3(s * (sr.at(h.x + e, h.y) - sr.at(h.x - e, h.y)) / (2.0 * e), s * (sr.at(h.x, h.y + e) - sr.at(h.x, h.y - e)) / (2.0 * e), -1.0));
float ci = -dot(d, n), t2 = 1.0 - 1.7769 * (1.0 - ci * ci);
float3 m = d + n * (2.0 * ci);
m.z = -abs(m.z);
return BB_THROUGH(lerp(bw.room(m, 0.0), Top.rgb * 0.8, smoothstep(-0.10, 0.25, t2)), d, away);
