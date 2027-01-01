// A soft round dot. Its light goes into the lit sum (red), and the grade gives it the lamp's colour as it does the animals' thin parts. Some are a
// little whiter than others and a glint whiter still: that is a little depth of the speck's own (green), by which the grade pales it; its light is
// raised by what that depth would take away, so a whiter speck is no dimmer. (Until the realism pass it mixed its own colour: jellies_grade.hlsl.)
float2 d = UV0 * 2.0 - 1.0;
float r2 = dot(d, d), dot_ = exp(-3.4 * r2) * saturate(4.0 - 4.0 * r2), k = dot_ * Tell.x * Bright * Specks * Glow * 0.6;
float deep = Tell.y * (1.8 * dot_ + 15.0 * k), t = 1.25 * deep;
return float3(k * (t > 0.0001 ? t / (1.0 - exp(-t)) : 1.0), deep, 0.0);
