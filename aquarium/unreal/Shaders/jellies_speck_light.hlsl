// A soft round dot in the lamp's colour, some a little whiter than others, and a glint whiter still.
float2 d = UV0 * 2.0 - 1.0;
float r2 = dot(d, d), k = exp(-3.4 * r2) * saturate(4.0 - 4.0 * r2) * Tell.x * Bright * Specks * Glow * 0.6;
return lerp(Tint.rgb, max(Tint.b, max(Tint.r, Tint.g)), Tell.y) * k;
