// A soft round dot in the lamp's colour, some a little whiter than others.
float2 d = UV0 * 2.0 - 1.0;
float k = exp(-4.0 * dot(d, d)) * saturate(4.0 - 4.0 * dot(d, d)) * Tell.x * Bright * Specks * Glow, white = 0.06 + 0.18 * Tell.y * Tell.y;
return lerp(Tint.rgb, max(Tint.b, max(Tint.r, Tint.g)), white) * k;
