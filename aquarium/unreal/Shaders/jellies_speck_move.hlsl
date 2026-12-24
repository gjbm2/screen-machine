// A speck: four corners round its texel of T_JellyPoints (rows 64-65), turned to the eye. Never under a pixel across: dimmed instead.
// UV0: the corner; UV1: texel, row. Focus: where the picture is sharp (cm behind the glass). Out: Tell = its light, a number of its own.
float4 p = Points.Load(int3(int(UV1.x + 0.5), int(UV1.y + Old + 0.5), 0));
float die = frac(sin(UV1.x * 12.9898 + UV1.y * 78.233) * 43758.5453), die2 = frac(die * 91.7), away = length(p.xyz - Eye), sharp = Focus - Eye.x;
float big = pow(die, 13.0), pixel = away * Px * 2.0;                                               // mostly very fine ones, a few larger
float size = 0.029 + 0.045 * big, blur = abs(1.0 - away / sharp) * 0.0008 * away, seen = sqrt(size * size + blur * blur + 0.8 * pixel * pixel);
// a flake turns over as it drifts, and catches the light
float turned = 0.5 + 0.5 * sin(Time * (0.35 + 1.3 * die2) + die * 239.0), t3 = turned * turned * turned;
float glint = lerp(1.0, 0.35 + 1.5 * t3 * t3, smoothstep(0.02, 0.25, big));
Tell = float2(saturate(p.w * 0.01) * pow(size / seen, 1.25) * glint * (0.65 + 0.7 * die2) * exp(-Far * max(p.x * 0.01, 0.0)) * smoothstep(25.0, 60.0, away), die2);
if (p.w <= 0.0) seen = 0.0;
return p.xyz + (Right * (UV0.x * 2.0 - 1.0) + Up * (UV0.y * 2.0 - 1.0)) * (1.3 * seen) - WP;
