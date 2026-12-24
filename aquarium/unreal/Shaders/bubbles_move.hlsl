// A quad of the bubbles' mesh, at its bubble and turned to the eye. Never smaller than about a pixel: dimmed instead. Or a length of a haze ribbon.
// Inputs: WP, Eye, Px (tan of half a pixel), UV0 (corner), UV1 (slot and quad, row), Old (0, or 80 for the frame before), Points, Right, Up, Near, Grid, Look.
// Out: Tell = (how much it covers, haze: 1 + the place along the trail in slots, a bubble: less its own number 0..1, a bubble: how well it is resolved 0..1; haze: the ribbon's own number, crowd).
int quads = int(Grid.y + 0.5), points = int(Grid.x + 0.5), at = int(floor(UV1.x)), row = int(UV1.y + 0.5), k = int((UV1.x - floor(UV1.x)) * Grid.y);
int y = row + int(Old + 0.5), next = at + 1 < points ? at + 1 : 0;
float4 a = Points.Load(int3(2 * at, y, 0)), b = Points.Load(int3(2 * at + 1, y, 0));
Tell = float4(0.0, 0.0, 0.0, 0.0);
if (b.y <= 0.0) return Eye - WP;                                                                      // nothing here: a quad of no size
float4 c = Points.Load(int3(2 * next, y, 0)), d = Points.Load(int3(2 * next + 1, y, 0));
float big, many, wide, crowd;
if (BB_PART != 1 && (BB_PART == 2 || k < BB_LINES)) {
	// a ribbon's piece: as wide as its share of the cloud, and turned to the eye
	int back = at > 0 ? at - 1 : points - 1, on = next + 1 < points ? next + 1 : 0, line_ = k % (BB_LINES / 2);
	float3 o = Points.Load(int3(2 * back + 1, y, 0)).y > 0.0 ? Points.Load(int3(2 * back, y, 0)).xyz : a.xyz * 2.0 - c.xyz;
	float3 e = d.y > 0.0 ? Points.Load(int3(2 * on, y, 0)).xyz : c.xyz;
	float f = 0.5 * (UV0.y + (k < BB_LINES / 2 ? 0.0 : 1.0)), t1, t2, t3, age;
	float3 p = bb.strand(float(at), f, line_, row, o, a, b, c, d, e, Grid, Look, wide, many, age);
	float m = clamp(f, 0.04, 0.96);
	float3 mid = bb.strand(float(at), m, line_, row, o, a, b, c, d, e, Grid, Look, t1, t2, t3);
	float3 to = bb.strand(float(at), m + 0.04, line_, row, o, a, b, c, d, e, Grid, Look, t1, t2, t3) - mid, from_ = mid - bb.strand(float(at), m - 0.04, line_, row, o, a, b, c, d, e, Grid, Look, t1, t2, t3), along = to + from_;
	float bend = length(cross(from_, to)) / max(length(from_) * length(to), 1e-6);                      // the sine of its turn here
	float3 sight = p - Eye, side = cross(along, sight);
	float away = length(sight), flat_ = length(side), own = bb.unit(bb.stir(uint(line_ + row * 64) + 77u)), lens = smoothstep(1.0, 1.3, away / max(Near, 1.0));
	// no wider than a third of a slot of it is long, and than the circle it bends on: a wide piece in a tight fold would show its corners
	float half_ = min(min(wide * (line_ < 2 ? 0.20 : 0.40 + 0.35 * own), 4.0 * length(along)), 0.5 * length(along) / max(bend, 1e-3));
	float dense = Look.x * many / (wide * 6.0);                                                        // bubbles too fine to be seen, for each square centimetre of the cloud's side
	crowd = 1.0 - exp(-5.0 * Look.x * many / (wide * wide));
	// near to, and on a finer screen, a pixel shows more of them bubble by bubble: there is less of it
	float fine = lerp(0.25, 1.0, smoothstep(0.05, 0.28, away * Px * 2.0));
	Tell = float4((1.0 - exp(-(line_ < 2 ? 0.95 : 0.75) * dense)) * (1.0 - 0.75 * crowd) * saturate(age * 2.5) * fine * lens * saturate((Grid.z - p.z) / half_) * smoothstep(0.05, 0.45, flat_ / max(length(along) * away, 1e-4)),
		1.0 + float(at) + f, own, crowd);
	if ((1.0 - exp(-0.75 * dense)) * fine < 0.012) half_ = 0.0;                                            // too faint to see, and as dear to paint as any
	return p + side * ((UV0.x * 2.0 - 1.0) * half_ / max(flat_, 1e-4)) - WP;
}
// Far away a bubble is less than a pixel and is dimmed by as much: fewer are drawn there, each for the more, down to half
float mean = b.z * 0.001 / max(length(a.xyz - Eye) * Px * Look.z, 1e-6);
float3 p = bb.place(at, k, row, a, b, c, d, Grid, Look, clamp(6.0 * mean * mean, 0.5, 1.0), big, many, wide, crowd);
float away = length(p - Eye), least = away * Px * Look.z, lens = smoothstep(1.0, 1.3, away / max(Near, 1.0));
float seen = max(big, least), share = (big * big) / (seen * seen);
Tell = float4(saturate(many * share) * lens, -bb.unit(bb.stir(uint(at * 1021 + k) + 5u)), 0.999 * smoothstep(1.3, 4.0, big / max(away * Px * 2.0, 1e-6)), crowd);
if (many <= 0.0) seen = 0.0;
return p + (Right * (UV0.x * 2.0 - 1.0) + Up * (UV0.y * 2.0 - 1.0)) * seen - WP;
