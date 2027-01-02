// From the mesh and the instance to jellies_move, and back. UV0, UV1: jellies_export.py. LP: the vertex in the mesh; WP: the same in the world, so
// WP - LP is where the animal is. Row: the instance's Variant. Old: 0 (80 is last frame's points, for a pass that asks where the vertex was:
// the animals' material gives 0 in both passes since the realism pass's stage 9, aq_jellies.py, moon()). Eye, Px: the camera, and the
// tangent of half a pixel. Returns how far to move the vertex. Out: Nrm, outward; Tell = the light that reaches this point, the animal's own number,
// how far its centre is from the eye (cm; for an arm, which has no gel to measure: the blade's half width here, in radii), and for a sheet the bell's radius (cm), for a ribbon how bright it is here; Lit = the way to the lamp, L,
// measured here: along L from the centre in bell radii, along L from the eye (cm), and the outward normal along L.
// The lamp is a bar of black light above the water along the top front of the tank (aquarium/handover/jellies.md, "The lamp"). The world works out
// the light at each animal's middle, x 40 (texel 7 w), and how fast it grows and which way, d ln(light) / d metre x 10 (texels 8-10 w). Lamp.x: how
// much of that growth is drawn across one animal. Lamp.y: the power all of it is raised to (1: as the lamp falls, 7 to 1 in the world between the
// animal under the bar and the one at the back of the bottom). Lamp.z: the power of the day's boost. Lamp.w: the most light one animal takes.
// Body: MPC_Jellies. Lit.w: the share of the lamp's light that the animal's own bell lets through to this point (1: in the open). Nrm.w: how
// surely the bell's near wall lies between this point and the eye (0..1).
// The engine asks for this whole text again and again in one vertex: once for the place, once for each coordinate set that carries numbers to
// the pixel, and once more for where the vertex was. The first answer is kept here and handed to the calls that follow in the same vertex (a
// static lives as long as one run of the shader). That only works among calls of ONE function, and the engine writes a Custom node out as
// another function, with statics of its own, wherever the text of an input differs or the scope does (HLSLMaterialTranslator.cpp,
// CustomExpression()). Until the realism pass's stage 9 the carried values were "vertex interpolators", each in a scope of its own, and "where
// it was" had other inputs: all of this ran four times a vertex in the first pass and five in the second, 4 ms of the P4000's 13.4 at 4K.
// aq_jellies.py, moon(), has how it is one function now, and must stay one. Old is part of the question: a pass that asked with last frame's
// points would have another answer.
static float kept_old = -1.0;
static float3 kept_at;
static float4 kept_nrm, kept_tell, kept_lit;
if (kept_old == Old) { Nrm = kept_nrm; Tell = kept_tell; Lit = kept_lit; return kept_at; }
JELLY j;
j.row = int(Row + Old + 0.5);
j.gel = Gel; j.fold = Fold; j.thread = Thread; j.differ = Own;
j.open(Points);
int part = int(UV1.x + 0.5);
if (j.at(Points, 0).w <= 0.0) { Nrm = float4(j.axis, 0.0); Lit = float4(0.0, 0.0, 0.0, 1.0); Tell = float4(0.0, 0.0, 1.0, 1.0); kept_old = Old; kept_nrm = Nrm; kept_tell = Tell; kept_lit = Lit; kept_at = float3(0.0, 0.0, 0.0) - LP; return kept_at; }          // nobody in this row
j.mouth(Points);
float many = UV1.x > part ? (UV1.x - part) * 100.0 : 1.0;                                          // the far meshes have fewer threads, each of them brighter
float3 home = WP - LP, eye = Eye - home, at, n = j.axis, way = j.axis;
float side = 0.0, half_ = 0.0, gain = j.rad, broad = 0.0;
float soft_ = saturate((home.x * 0.01 - Depth.y) / Depth.z);                                       // far back everything is a little out of focus
if (part <= 1) at = j.bell(Points, UV0.x, UV0.y, part == 1, n);
else if (part == 3) {
	// no frill finer than this mesh can bend: with under eight steps a wave a round ruffle is a row of thorns
	float steps = (UV1.x - 3.0) * 1000.0, fw = Fold.w * (UV1.y > 3.5 ? 0.78 : 1.0);            // (a second lip, UV1.y from 4, has 0.78 of the waves: JELLY::arm)
	at = j.arm(Points, UV1.y, UV0.x, UV0.y, saturate(steps / (0.45 * fw) * 0.25 - 1.0), saturate(steps / fw * 0.25 - 1.0), n, way, broad);
} else if (part == 4) {
	// the margin's own line: one even line all the way round, a little beaded
	at = j.bell(Points, j.own.edge(UV0.y, Fold.y) - 0.004, UV0.y, true, n);
	float3 none, next = j.bell(Points, j.own.edge(UV0.y + 0.002, Fold.y) - 0.004, UV0.y + 0.002, true, none);
	way = next - at;
	side = UV0.x * 2.0 - 1.0;
	half_ = Rim.x;
	float flat_on = abs(dot(n, normalize(eye - at)));                                              // the margin is a thin lip: seen flat, face on, it is a faint line; edge on, from the side, the bright one
	gain = Rim.y * (0.8 + 0.4 * j.own.bumps(UV0.y * 96.0, j.seed + 5.0, 96.0)) * (0.45 + 0.55 * sqrt(j.own.lobe(UV0.y, Fold.y).y)) * (1.0 + 0.3 * sin(UV0.y * 18.8495559 + j.seed * 40.0)) * (1.0 - 0.65 * smoothstep(0.25, 0.85, flat_on));   // its weight is the lobes': full along a lobe, thin in a notch, no two lobes alike (jellies_light has the same for the line drawn in the sheet)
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
		at = j.arm(Points, floor(u), lerp(s0, s1, t), frac(u), 0.25, 0.0, n, way, broad);         // it hangs beside the frills more than it follows them
		half_ = Arm.x * (1.0 - 0.6 * t);
		gain = Arm.y * min(many, 2.0) * (1.0 - 0.85 * t) * (0.35 + 0.9 * r3) * smoothstep(0.0, 0.2, t);
		float ha = j.own.die(j.seed, 21.0);
		if (frac(ha * 17.9) < 0.2 * Own.w && floor(frac(ha * 323.1) * 4.0) == floor(u) && s1 > 0.30 + 0.45 * frac(ha * 141.3)) gain = 0.0;   // none hangs from what a torn arm has lost (jellies_light)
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
	gain = -0.8 * log(1.0 - wide / seen * (1.0 - exp(-1.25 * gain)));                              // spread over more than its own width it keeps its light, not its depth: the share of the pixel it fills, of what it would show there (look3-camera.md, 4b). A thin line: as before, gain x wide / seen
	n = look * (1.0 / max(far_, 0.0001));
}
// What presses against the glass lies flat on it. The camera draws from the glass on: a skin that reached through was cut off there, and the sheet
// behind it, which takes light away, left a black hole in the bell. Everything is moved by the same rising curve, so no sheet passes another.
float deep = home.x + at.x;
at.x = at.x + 0.5 * (sqrt(deep * deep + 0.36) - deep);
// The lamp's light here: what reaches the middle; along the arms and threads more towards the lamp and less away from it (the bell's lamp side is
// its gel's and its sheets' own, in jellies_light); then it dies away with the water in front of the animal on the way to the eye. Without the
// world's number (an older world) the old mean.
float shine = j.at(Points, 7).w, rise = 0.0;
float3 grow = float3(j.at(Points, 8).w, j.at(Points, 9).w, j.at(Points, 10).w) * 0.1, L = normalize(grow + float3(0.0, 0.0, 0.05));
shine = shine > 0.0 ? shine * 0.025 : 0.8;
if (part >= 2) rise = clamp(Lamp.x * dot(grow, at) * 0.01, -1.0, 1.0);                         // arms and threads; the bell's sheets keep its middle's, or its gel would not add up
float3 lamp3 = float3(dot(at, L) / j.rad, dot(home + at - Eye, L), dot(n, L));
// An arm has no gel, so the first two are free there, and the pixel shader needs two numbers for the crimp it draws as a tilted normal: how the
// arm's own direction lies to the eye and to the lamp. (No place of its own: that costs a sixth of a frame.)
if (part == 3) lamp3 = float3(dot(way, normalize(eye - at)), dot(way, L), lamp3.z);
// The bell's own shade (aquarium/handover/wip/jellies/look3-gel.md, 2.3), and what is seen through its wall. The way from here to the lamp: for
// a point of the wall it goes through the bell if the wall faces away from the lamp here (and the way does not leave by the mouth), and for an
// arm, a thread, a hair or the margin's line if it goes in at the mouth from below or, from inside, does not come out at the mouth. Then one wall of the bell stands in it, and stops its share of the
// lamp's light: its depth (skin, under sheet, and ring, gonads, canals and stomach spread evenly over the dome: the lamp is a bar, and sharp
// they drew a hard line across the arms) over a middling cosine, times Shade.x, how much more of the light the tissue stops than it shows.
// The rest of the tank's light (Shade.y: the lamp block's fill) comes from every side. So the arms' roots under the bell are dimmer than their
// tips, and the side of the bowl turned from the lamp is darker. The gel takes no shade: its sum is signed, and only adds up if every sheet of
// one animal has the same weight.
float3 lamp_ = j.through(at, L), eye_ = j.through(at, normalize(eye - at));
float over_ = smoothstep(-0.15, 0.15, dot(at - j.bc, j.bx) / j.ba);                                // over the rim's plane, evenly
float shaded = part <= 1 ? smoothstep(0.0, 0.8, -dot(n, L)) * (1.0 - lamp_.y) : lerp(lamp_.x, lamp_.z * (1.0 - lamp_.y), over_);
float dens = (Power.x + Power.y) * 0.020 + 0.002 + Rim.z * 0.0073 + Power.w * 0.049 + Power.z * 0.0082;
// Both ride in the fourth place of what is carried to the pixel anyway (Lit, Nrm): a value of their own made the engine work the whole vertex out
// once more, 2.5 ms of the P4000's 16 at 4K (until stage 9; now there is no coordinate set left for one: aq_jellies.py, moon()). Nrm.w: the under sheet's far wall is seen through the near wall unless the way to the eye goes out
// at the mouth.
Lit = float4(lamp3, lerp(1.0, (1.0 - Shade.y) * exp(-1.8 * Shade.x * dens) + Shade.y, shaded));
Nrm = float4(n, 1.0 - eye_.y);
// The lamp and the water between, then the day's boost (Body: the service raises it in a bright room), and then a soft ceiling, Lamp.w: an animal
// right under the bar, or any near one by day, would otherwise have its whole body past white, and on the TVs past the HDR knee, which is for lines.
// Below about half of Lamp.w nothing changes; the dim animals take the day in full.
float reach = pow(max(shine * exp(rise) * exp(-Depth.x * max(home.x * 0.01, 0.0)), 0.0001), Lamp.y) * pow(max(Body, 0.0001), Lamp.z), over = reach / max(Lamp.w, 0.0001);
Tell = float4(j.light * reach / sqrt(sqrt(1.0 + over * over * over * over)), j.seed, part == 3 ? broad : length(eye), gain);
kept_old = Old; kept_nrm = Nrm; kept_tell = Tell; kept_lit = Lit; kept_at = at - LP;
return kept_at;
