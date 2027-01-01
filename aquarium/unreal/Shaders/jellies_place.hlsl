// From the mesh and the instance to jellies_move, and back. UV0, UV1: jellies_export.py. LP: the vertex in the mesh; WP: the same in the world, so
// WP - LP is where the animal is. Row: the instance's Variant. Old: 0, or 80 in the pass that asks where it was. Eye, Px: the camera, and the
// tangent of half a pixel. Returns how far to move the vertex. Out: Nrm, outward; Tell = the light that reaches this point, the animal's own number,
// how far its centre is from the eye (cm), and for a sheet the bell's radius (cm), for a ribbon how bright it is here; Lit = the way to the lamp, L,
// measured here: along L from the centre in bell radii, along L from the eye (cm), and the outward normal along L.
// The lamp is a bar of black light above the water along the top front of the tank (aquarium/handover/jellies.md, "The lamp"). The world works out
// the light at each animal's middle, x 40 (texel 7 w), and how fast it grows and which way, d ln(light) / d metre x 10 (texels 8-10 w). Lamp.x: how
// much of that growth is drawn across one animal. Lamp.y: the power all of it is raised to (1: as the lamp falls, 7 to 1 in the world between the
// animal under the bar and the one at the back of the bottom). Lamp.z: the power of the day's boost. Lamp.w: the most light one animal takes.
// Body: MPC_Jellies.
JELLY j;
j.row = int(Row + Old + 0.5);
j.gel = Gel; j.fold = Fold; j.thread = Thread;
j.open(Points);
int part = int(UV1.x + 0.5);
if (j.at(Points, 0).w <= 0.0) { Nrm = j.axis; Lit = float3(0.0, 0.0, 0.0); Tell = float4(0.0, 0.0, 1.0, 1.0); return float3(0.0, 0.0, 0.0) - LP; }          // nobody in this row
float many = UV1.x > part ? (UV1.x - part) * 100.0 : 1.0;                                          // the far meshes have fewer threads, each of them brighter
float3 home = WP - LP, eye = Eye - home, at, n = j.axis, way = j.axis;
float side = 0.0, half_ = 0.0, gain = j.rad;
float soft_ = saturate((home.x * 0.01 - Depth.y) / Depth.z);                                       // far back everything is a little out of focus
if (part <= 1) at = j.bell(Points, UV0.x, UV0.y, part == 1, n);
else if (part == 3) {
	// no frill finer than this mesh can bend: with under ten steps a wave a round frill is a row of thorns
	float steps = (UV1.x - 3.0) * 1000.0, waves = Fold.w * 0.1591549;
	at = j.arm(Points, UV1.y, UV0.x, UV0.y, saturate(steps / (0.29 * waves) * 0.25 - 1.0), saturate(steps / waves * 0.25 - 1.0), n, way);
} else if (part == 4) {
	// the margin's own line: one even line all the way round, a little beaded
	at = j.bell(Points, j.own.edge(UV0.y, Fold.y) - 0.004, UV0.y, true, n);
	float3 none, next = j.bell(Points, j.own.edge(UV0.y + 0.002, Fold.y) - 0.004, UV0.y + 0.002, true, none);
	way = next - at;
	side = UV0.x * 2.0 - 1.0;
	half_ = Rim.x;
	gain = Rim.y * (0.8 + 0.4 * j.own.bumps(UV0.y * 96.0, j.seed + 5.0, 96.0));
} else if (part == 5) {
	// the fringe's curtain, and which way it faces: its hairs are drawn in it (jellies_light)
	float3 none, next = j.skirt(Points, UV0.y + 0.004, UV0.x * Thread.z, none);
	at = j.skirt(Points, UV0.y, UV0.x * Thread.z, way);
	n = normalize(cross(way, next - at) + j.axis * 0.00001);
} else {
	float t = UV0.x, r1 = j.own.die(UV1.y * 91.0, 1.0), r2 = j.own.die(UV1.y * 57.0, 2.0), r3 = j.own.die(UV1.y * 73.0, 3.0), sway;
	if (UV1.y >= 0.0) {
		// one of the few real threads that stray across the fringe, each of its own length
		at = j.skirt(Points, UV1.y, t * Thread.z * (0.7 + 0.45 * r1), way);
		half_ = Thread.x * (1.0 - 0.5 * t);
		gain = Thread.w * min(many, 2.0) * smoothstep(0.0, 0.06, t) * (1.0 - 0.8 * t) * (0.6 + 0.6 * r3);
		sway = 0.030;
	} else {
		// a loose thread of an arm: it leaves the sheet somewhere and ends somewhere
		float s0 = 0.05 + 0.6 * r2, s1 = min(s0 + 0.2 + 0.35 * r1, 1.0), u = -UV1.y;
		at = j.arm(Points, floor(u), lerp(s0, s1, t), frac(u), 0.25, 0.0, n, way);         // it hangs beside the frills more than it follows them
		half_ = Arm.x * (1.0 - 0.6 * t);
		gain = Arm.y * min(many, 2.0) * (1.0 - 0.85 * t) * (0.35 + 0.9 * r3) * smoothstep(0.0, 0.2, t);
		sway = 0.085;
	}
	// each strays a little by itself, by where it is in the water
	float3 p = (home + at) * 0.385;
	at = at + (float3(sin(p.y * 1.1 + p.z * 0.9 + r1 * 1.5), sin(p.z * 1.2 - p.x * 0.8 + r2 * 1.5 + 2.0), sin(p.x + p.y * 0.7 + r3 * 1.5 + 4.0)) * 0.8
		+ float3(sin(p.z * 2.3 - p.y * 1.7 + r2 * 3.0), sin(p.x * 2.1 + p.z * 1.9 + r3 * 3.0), sin(p.y * 2.2 - p.x * 2.0 + r1 * 3.0)) * 0.5
		+ (float3(r1, r2, r3) - 0.5) * 1.3) * (sway * t * j.rad);
	side = UV0.y * 2.0 - 1.0;
}
if (half_ > 0.0) {
	// a ribbon turned to the eye: a fine line, never thinner than a pixel and a half (it is dimmed instead: Persson's phone-wire rule), on a ribbon
	// twice as wide, so that the pixel shader rounds its edges. (Until 1 Jan: four times as wide and a veil over all of it, which made one sheet.)
	float3 look = eye - at, across = cross(way, look);
	float far_ = length(look), wide = half_ * j.rad, seen = max(wide, far_ * Px * (1.5 + 2.5 * soft_));
	at = at + across * (side * 2.0 * seen / max(length(across), 0.000001));
	gain = gain * wide / seen;
	n = look * (1.0 / max(far_, 0.0001));
}
// What presses against the glass lies flat on it. The camera draws from the glass on: a skin that reached through was cut off there, and the sheet
// behind it, which takes light away, left a black hole in the bell. Everything is moved by the same rising curve, so no sheet passes another.
float deep = home.x + at.x;
at.x = at.x + 0.5 * (sqrt(deep * deep + 0.36) - deep);
Nrm = n;
// The lamp's light here: what reaches the middle; along the arms and threads more towards the lamp and less away from it (the bell's lamp side is
// its gel's and its sheets' own, in jellies_light); then it dies away with the water in front of the animal on the way to the eye. Without the
// world's number (an older world) the old mean.
float shine = j.at(Points, 7).w, rise = 0.0;
float3 grow = float3(j.at(Points, 8).w, j.at(Points, 9).w, j.at(Points, 10).w) * 0.1, L = normalize(grow + float3(0.0, 0.0, 0.05));
shine = shine > 0.0 ? shine * 0.025 : 0.8;
if (part >= 2) rise = clamp(Lamp.x * dot(grow, at) * 0.01, -1.0, 1.0);                         // arms and threads; the bell's sheets keep its middle's, or its gel would not add up
Lit = float3(dot(at, L) / j.rad, dot(home + at - Eye, L), dot(n, L));
// The lamp and the water between, then the day's boost (Body: the service raises it in a bright room), and then a soft ceiling, Lamp.w: an animal
// right under the bar, or any near one by day, would otherwise have its whole body past white, and on the TVs past the HDR knee, which is for lines.
// Below about half of Lamp.w nothing changes; the dim animals take the day in full.
float reach = pow(max(shine * exp(rise) * exp(-Depth.x * max(home.x * 0.01, 0.0)), 0.0001), Lamp.y) * pow(max(Body, 0.0001), Lamp.z), over = reach / max(Lamp.w, 0.0001);
Tell = float4(j.light * reach / sqrt(sqrt(1.0 + over * over * over * over)), j.seed, length(eye), gain);
return at - LP;
