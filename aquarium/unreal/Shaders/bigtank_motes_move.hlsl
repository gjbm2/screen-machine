// What hangs in the water: fine specks in front of the glass, carried slowly along it. One mesh of quads (SM_BigTankMotes); a speck's place comes
// from its four random numbers (the vertex colour), not from its corners, and it goes round a box, fading out at the faces where it would be seen
// to jump. Always at least a pixel wide: the light, not the size, falls with distance; just behind the glass it is out of focus, wide and faint.
// Inputs: UV (corner), VC (random), Time, Cam, Fwd, Right, Up, Near, Px (tan of half a pixel). Out: Light.
// BT_MOTE_BOX, BT_MOTE_AT: the box and its middle, cm. BT_MOTE: light (0: none), the common drift along the glass cm/s, size.
float3 box = float3(@BT_MOTE_BOX@), mo = float3(@BT_MOTE@);
float4 n = round(VC * 255.0);
float3 h = frac(float3(dot(n, float4(0.6180, 0.0137, 0.3719, 0.1071)), dot(n, float4(0.2361, 0.7549, 0.0291, 0.4142)), dot(n, float4(0.0443, 0.3247, 0.8191, 0.7321))));
float3 own = float3((VC.r - 0.5) * 0.8, mo.y * (0.7 + 0.6 * VC.g), -0.15 - 0.4 * VC.b);          // cm/s: with the water along the glass, sinking a little
float3 w = frac(h + own * Time / box);
float3 c = (w - 0.5) * box + float3(@BT_MOTE_AT@) + float3(3.0, 4.0, 3.0) * sin(Time * (0.05 + 0.08 * VC.gbr) + 40.0 * VC.rgb);
float edge = smoothstep(0.0, 0.06, w.x) * smoothstep(1.0, 0.90, w.x) * smoothstep(0.0, 0.03, w.y) * smoothstep(1.0, 0.97, w.y) * smoothstep(0.0, 0.08, w.z) * smoothstep(1.0, 0.92, w.z);
float3 r = c - Cam;
float dist = length(r);
float water = max(dist - Near * dist / max(dot(r, Fwd), 1e-3), 0.0);                          // cm of water in front of it
float size = mo.z * (0.03 + 0.10 * VC.a * VC.a * VC.a * VC.a);                                // radius, cm: most are fine, a few are flakes
float seen = max(size + 0.2 * exp(-water / 30.0), dist * Px * 0.9);
Light = edge * (size * size) / (seen * seen) * smoothstep(1.0, 8.0, water);
return c + (Right * (UV.x * 2 - 1) + Up * (UV.y * 2 - 1)) * seen;
