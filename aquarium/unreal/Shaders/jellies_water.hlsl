// The water behind everything: next to black, always a little blue whatever the lamp, lighter towards the top. On one far wall, so the two windows agree.
float2 p = float2(WP.y, WP.z) * 0.01;
float up = saturate(p.y / 3.8 + 0.5);
return lerp(float3(0.0006, 0.0018, 0.0130), Tint.rgb * 0.011, 0.08) * ((0.2 + 1.4 * up) * (0.75 + 0.35 * exp(-0.08 * p.x * p.x)) * 0.8 * Water);
