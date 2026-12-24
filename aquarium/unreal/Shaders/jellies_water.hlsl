// The water behind everything: next to black, a little lighter towards the top and the middle. On one far wall, so the two windows agree.
float2 p = float2(WP.y, WP.z) * 0.01;
float k = 0.55 + 1.7 * exp(-0.5 * p.x * p.x / 2.9 - 0.8 * (p.y - 1.3) * (p.y - 1.3)) - 0.12 * saturate(-p.y);
return lerp(Tint.rgb, max(Tint.b, max(Tint.r, Tint.g)), 0.02) * (0.0028 * max(k, 0.0) * Water);
