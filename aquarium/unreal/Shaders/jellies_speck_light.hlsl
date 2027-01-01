// A soft round dot in the lamp's colour, some a little whiter than others, and a glint whiter still. A bright one goes towards white, as the grade
// used to do for everything (from 0.55 up): the specks look as they did on 27 Dec.
float2 d = UV0 * 2.0 - 1.0;
float r2 = dot(d, d), k = exp(-3.4 * r2) * saturate(4.0 - 4.0 * r2) * Tell.x * Bright * Specks * Glow * 0.6;
float3 v = lerp(Tint.rgb, max(Tint.b, max(Tint.r, Tint.g)), Tell.y) * k;
float most = max(v.r, max(v.g, v.b)), over = max(most - 0.55, 0.0);
return v + (most - v) * (0.72 * over / (over + 0.9));
