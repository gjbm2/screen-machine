// The waterline on the glass, one see-through material on thin instanced planes just inside the panes: the bright line where the water climbs
// the glass (the meniscus), which rides the ripples and glints where one tips it, and the pale mineral band above it. Along: an instance's
// number, 0 on the front (or back) glass, 1 on an end.
// Inputs: WP, Along, Time, Level, and the shell's. Outputs: return (colour), Alpha.
float3 q = ts.drawn(WP);
float2 on = Along < 0.5 ? float2(q.x, 0.0) : float2(sign(q.x) * 0.5 * ts.Box.x, q.z * (q.y < ts.Box.w ? @TS_K@ : 1.0));
float h;
float2 g = ts.slope(on, h);
float tip = (Along < 0.5 ? g.y : g.x) / max(ts.Bed.z, 1e-4);
float y = q.y - ts.Box.w - h, m = ts.Mark.y, soft = 0.0006;
float bright = smoothstep(-0.3 * m - soft, -0.3 * m + soft, y) * (1.0 - smoothstep(m - soft, m + soft, y));
float band = smoothstep(m - soft, m + soft, y) * (1.0 - smoothstep(m + ts.Mark.x - soft, m + ts.Mark.x + 4.0 * soft, y));
float lamp = min(ts.L[0].w + ts.L[1].w + ts.L[2].w + ts.L[3].w, 1.5) * Level;
float glint = clamp(0.75 + 0.35 * tip, 0.35, 1.7);
Alpha = saturate(0.75 * bright + 0.12 * band);
return (float3(0.70, 0.76, 0.73) * (glint * bright) + float3(0.06, 0.066, 0.063) * band) * lamp / max(Alpha, 1e-3);
