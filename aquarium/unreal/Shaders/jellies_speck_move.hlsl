// A speck: four corners round its texel of T_JellyPoints (rows 64-79), turned to the eye. Never under 1.8 pixels across: dimmed instead.
// UV0: the corner; UV1: texel, row. Out: Tell = its light, a number of its own.
float4 p = Points.Load(int3(int(UV1.x + 0.5), int(UV1.y + Old + 0.5), 0));
float die = frac(sin(UV1.x * 12.9898 + UV1.y * 78.233) * 43758.5453), die2 = frac(die * 91.7), away = length(p.xyz - Eye);
float size = 0.045 * exp(0.55 * (die + die2 + frac(die * 377.3) - 1.5) * 2.0), seen = max(size, away * Px * 1.8);      // cm, sizes as scattered as marine snow's
float near_ = smoothstep(4.0, 14.0, away);                                                     // none against the glass
Tell = float2(saturate(p.w * 0.01) * (size * size) / (seen * seen) * exp(-Far * max(p.x * 0.01, 0.0)) * near_, die2);
if (p.w <= 0.0) seen = 0.0;
return p.xyz + (Right * (UV0.x * 2.0 - 1.0) + Up * (UV0.y * 2.0 - 1.0)) * (2.0 * seen) - WP;
