// The worms' skin, after reef_common. Tell: worm_move's colour and light, worked out at the corners: a feather is a pixel or two wide.
float3 nrm = normalize(N), base = Tell.rgb, sss = base * 0.75;
float ao = saturate(Tell.w), rough = 0.55, spec = 0.22;
Glow = base * Light.y * ao * aq.tint(path);
