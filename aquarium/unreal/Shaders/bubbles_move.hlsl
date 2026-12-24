// A quad of the bubbles' mesh, at its bubble and turned to the eye. Never smaller than about a pixel: dimmed instead.
// Inputs: WP, Eye, Px (tan of half a pixel), UV0 (corner), UV1 (slot and quad, row), Old (0, or 80 for the frame before), Points, Right, Up, Near, Grid, Look.
// Out: Tell = (how much it covers, haze: 1, a bubble: less its own number 0..1, a bubble: how well it is resolved 0..1; haze: the patch's own number, crowd).
int quads = int(Grid.y + 0.5), points = int(Grid.x + 0.5), at = int(floor(UV1.x)), row = int(UV1.y + 0.5), k = int((UV1.x - floor(UV1.x)) * Grid.y);
int y = row + int(Old + 0.5), next = at + 1 < points ? at + 1 : 0;
float4 a = Points.Load(int3(2 * at, y, 0)), b = Points.Load(int3(2 * at + 1, y, 0));
Tell = float4(0.0, 0.0, 0.0, 0.0);
if (b.y <= 0.0) return Eye - WP;                                                                      // nothing here: a quad of no size
float4 c = Points.Load(int3(2 * next, y, 0)), d = Points.Load(int3(2 * next + 1, y, 0));
float big, many, wide, crowd;
float3 p = bb.place(at, k, row, a, b, c, d, Grid, Look, big, many, wide, crowd);
float away = length(p - Eye), least = away * Px * Look.z, lens = smoothstep(1.0, 1.3, away / max(Near, 1.0));
// haze is the air that a pixel cannot show bubble by bubble: near to, and on a finer screen, there is less of it
if (k < 4) many *= lerp(0.25, 1.0, smoothstep(0.05, 0.28, away * Px * 2.0));
float seen = max(big, least);
float share = (big * big) / (seen * seen);
Tell = float4(k < 4 ? saturate(many) * lens : saturate(many * share) * lens, k < 4 ? 1.0 : 0.0, k < 4 ? bb.unit(bb.stir(uint(at * 4 + k) + 77u)) : 0.999 * smoothstep(1.3, 4.0, big / max(away * Px * 2.0, 1e-6)), crowd);
if (k >= 4) Tell.y = -bb.unit(bb.stir(uint(at * 1021 + k) + 5u));
if (many <= 0.0) seen = 0.0;
return p + (Right * (UV0.x * 2.0 - 1.0) + Up * (UV0.y * 2.0 - 1.0)) * seen - WP;
