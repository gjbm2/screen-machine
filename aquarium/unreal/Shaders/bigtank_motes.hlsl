// A speck in the water: a soft dot, lit by the lamps as the sand is (their pools, their front zone, less with depth) and dimmed by the water between.
// Inputs: WP, Cam, Fwd, Near, UV, Light.
float2 e = UV * 2 - 1;
float a = saturate(1 - dot(e, e));
float3 p = WP * 0.01, to = float3(@BT_TO_LAMP@), mo = float3(@BT_MOTE@);
float2 fall = float2(@BT_FALL@);
float depth = max(@BT_DEEP@ - p.z, 0.0);
float2 q = p.xy + to.xy * (depth / to.z);
float lit = (@BT_FLOOD@ + bt.front(q.x) * (0.35 + 1.5 * bt.lamps(q))) * fall.x * exp(-fall.y * depth);
// spread unevenly, thick here and thin there, as the water carries them
float drift = bt.noise(p.xy * 0.8 + p.z * 0.5) * 0.6 + bt.noise(p.yz * 1.7 + 11.0) * 0.4;
lit *= 0.15 + 2.2 * smoothstep(0.38, 0.72, drift);
return float3(0.55, 0.90, 1.0) * (a * a * Light * lit * mo.x) * bt.tint(bt.path(WP, Cam, Fwd, Near));
