// The line where the water climbs the front glass, one see-through strip just inside it: along the picture's top edge in a full tank, across
// the picture where there is air above. It rides the ripples. As in the film: a thin dark line (a small lens that looks into the dark air
// above), with short white glints under it where a ripple tips it to the lamps; and, over a line with air above it, a pale mineral band.
// In a full tank nothing: its line is at the picture's top edge, where a real tank's is hidden above the glass one sees, and drawn there it was a
// black hair along the top like a frame (25 Dec).
// Inputs: WP, Time, Level, and the shell's. Outputs: return (colour), Alpha.
Alpha = 0.0;
if (ts.Ends.z < 0.5) return float3(0, 0, 0);
float3 q = ts.drawn(WP);
float h;
float2 g = ts.slope(float2(q.x, 0.0), h);
float y = q.y - ts.Box.w - h, m = ts.Mark.y, soft = 0.0005, lamp = min(ts.Mist.w, 1.5) * Level;
float over = ts.Ends.z > 0.5 ? 1.0 - smoothstep(m - soft, m + soft, y) : 1.0;
float dark = smoothstep(-0.4 * m - soft, -0.4 * m + soft, y) * over;
float glint = smoothstep(-0.75 * m - soft, -0.75 * m + soft, y) * (1.0 - smoothstep(-0.1 * m - soft, -0.1 * m + soft, y)) * clamp(g.y / max(0.05, 0.9 * ts.Bed.z) - 0.55, 0.0, 1.2);
float band = ts.Mark.x > 0.0 ? smoothstep(m - soft, m + soft, y) * (1.0 - smoothstep(m + ts.Mark.x - soft, m + ts.Mark.x + 4.0 * soft, y)) : 0.0;
Alpha = saturate(0.72 * dark + 0.12 * band + 0.35 * glint);
return (float3(0.71, 0.75, 0.73) * glint + float3(0.030, 0.033, 0.031) * band) * lamp / max(Alpha, 1e-3);
