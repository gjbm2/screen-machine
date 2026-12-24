// The picture's last step, before the engine's own encoding (its tone curve is off): what is brighter than the lamp's colour can show goes towards
// white, bright light rolls off softly, the dark end is lifted as a screen shows it, and a grain of half a step hides the bands in the near-black.
float3 v = max(Scene.rgb, 0.0);
float most = max(v.r, max(v.g, v.b));
float over = max(most - 0.55, 0.0);
v = v + (most - v) * (0.72 * over / (over + 0.9));
float3 s = pow(1.0 - exp(-1.25 * v), 1.0 / 2.1);
float g = frac(52.9829189 * frac(dot(floor(Pixel), float2(0.06711056, 0.00583715)))) - 0.5;
s = saturate(s + g * (Grain / 255.0));
return float3(s.r <= 0.04045 ? s.r / 12.92 : pow((s.r + 0.055) / 1.055, 2.4), s.g <= 0.04045 ? s.g / 12.92 : pow((s.g + 0.055) / 1.055, 2.4),
              s.b <= 0.04045 ? s.b / 12.92 : pow((s.b + 0.055) / 1.055, 2.4));
