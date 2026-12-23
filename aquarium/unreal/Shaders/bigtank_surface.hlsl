// The underside of the surface, seen only as a thin bright band far off: slow broken light. Inputs: WP, Cam, Fwd, Near, Time.
float path = bt.path(WP, Cam, Fwd, Near);
float2 q = WP.xy * 0.01;
float a = bt.noise(float2(q.y * 2.3 + Time * 0.55, q.x * 0.85 - Time * 0.35)) * 0.5 + 0.5 * bt.noise(float2(q.y * 5.3 - Time * 0.8, q.x * 1.9 + Time * 0.7));
return (0.2 + 2.6 * max(a - 0.5, 0.0)) * float3(0.32, 0.82, 1.0) * bt.tint(path);
