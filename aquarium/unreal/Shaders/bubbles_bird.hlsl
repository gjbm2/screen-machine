// The light on that bird: the same lines as `body` in tools/bubbles_film.py. After bubbles_water.hlsl. Inputs: WP, Cam, Fwd, Near, N, Colour, Silver (bubbles_coat.hlsl's) and the water's four.
float3 I = WP - Cam;
float away = length(I), deep = max(-WP.z, 0.0) * 0.01;
I /= away;
float3 n = normalize(N);
if (dot(n, I) > 0.0) n = -n;
float3 light = BB_ROOM(float3(0.0, 0.0, 1.0), deep) * (saturate(n.z * 0.75 + 0.25) * 0.8 + 0.16) + BB_ROOM(normalize(float3(-Fwd.xy, 0.0)), deep);
float3 refl = BB_ROOM(I - n * (2.0 * dot(I, n)), deep);
float face = 1.0 + dot(I, n);
float3 col = Colour.rgb * light + refl * (0.02 + 0.10 * face * face * face);
col = lerp(col, light * 0.60 + refl * 0.25, Silver * 0.90);
return BB_THROUGH(col, I, max(away - Near * away / max(dot(WP - Cam, Fwd), 1e-3), 0.0) * 0.01);
