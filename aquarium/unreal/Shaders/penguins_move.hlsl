// A Humboldt penguin's own movement, for one vertex of its one soft skin (aquarium/tools/penguins_bird.py; how: aquarium/handover/wip/penguins/shapes.md, "For the shader").
// It does what penguins_bird.Bird.posed does to the same point from the same numbers, and aquarium/tools/penguins_move_check.py lays the two side by side on every
// point over a stroke. The body is bent along its middle line (penguins_body.middle: 81 steps from the bill, as _line takes them); a wing's points go by
// penguins_bird.on_wing, a foot's as Bird.posed has them; a point near a joint is the limb's and the body's, by its `hold`.
// In: LP (cm: the resting bird of 65 cm, x its nose, y its right, z up; the origin the motion model's pivot), Nw (its normal, world), Part (UV1), More (UV2),
// VC (its colour: r the part 0 body, .25 left wing, .5 right wing, .75 left foot, 1 right foot; g its hold), Ex Ey Ez (the instance's axes in the world, as long
// as its scale: nose, right, up). The record, each now and in the frame before: Bend (the curl), K (head to the right, head up, arch; -1..1), WL, WR (a wing's
// flap at the shoulder and the tip, sweep, twist at the shoulder; -1..1), T7 (each wing's twist at .7 of the span), Legs (left and right leg, left and right web).
// Far: 0 near the camera, 1 further, 2 far (aq_penguins.bird decides, the same for all its points): its middle line is walked in 80, 20 or 10 steps (27 Dec: 80 birds).
// Returns the offset in the world, cm. Nrm: the moved normal, world.
#ifdef SHADOW_DEPTH_SHADER
// its shadow is the resting bird's, carried with it (27 Dec, 80 birds: the shadow pages ran the whole movement for every bird, the largest part of its cost)
Nrm = Nw;
return float3(0.0, 0.0, 0.0);
#else
struct PENGUIN {
	float side, up, curl, arch;
	float3 p0, p1, q0, q1;                 // the middle line at the grid's two points about s, and about the pivot
	float a0, a1, e0, e1;
	float3 tangent(float a, float e) { return float3(sin(a) * cos(e), sin(e), cos(a) * cos(e)); }
	float angle(float s) {
		float hn = saturate((@NECK_FROM@ - s) / @NECK_OVER@);
		return -(side + curl * @NECK@) * hn + curl * (@TRUNK@ * (s - 0.5) + @TAIL@ * saturate((s - 0.72) / 0.25));
	}
	float rise(float s) { return -up * saturate((@NECK_FROM@ - s) / @NECK_OVER@) + arch * (s - 0.5); }
	// the line from the bill (penguins_body._line): the half sum of each two neighbouring tangents, step by step; kept at i, i + 1, j, j + 1, and no further
	void walk(int i, int j, int n) {
		float3 p = float3(0.0, 0.0, 0.0), q = float3(0.0, 0.0, 0.0);
		int last = max(i, j) + 1;
		for (int m = 0; m <= last; m++) {
			float s = m / float(n), a = angle(s), e = rise(s);
			float3 t = tangent(a, e);
			if (m > 0) p += 0.5 * (t + q);
			q = t;
			if (m == i) { p0 = p; a0 = a; e0 = e; }
			if (m == i + 1) { p1 = p; a1 = a; e1 = e; }
			if (m == j) q0 = p;
			if (m == j + 1) q1 = p;
		}
	}
	// a wing's axes (penguins_body.blade): along the span, leading edge to trailing, the face's normal
	float3 span, chord, nor;
	void blade(float sg, float f, float w, float t) {
		float cf = cos(f), sf = sin(f), cs = cos(w), sw = sin(w), ct = cos(t), st = sin(t);
		span = float3(sg * cs * cf, cs * sf, sw);
		float3 c = float3(-sg * sw * cf, -sw * sf, cs), n = float3(-sg * sf, cf, 0.0);
		chord = ct * c - st * n;
		nor = ct * n + st * c;
	}
};
PENGUIN pg;
float3 HG = float3(@HINGE@), HP = float3(@HIP@), RW = float3(@REST@);          // the right shoulder, the right hip (m); the wing as it lies in the mesh (rad)
pg.side = K.x * @LOOK@; pg.up = K.y * @LOOK@; pg.curl = Bend; pg.arch = K.z * @ARCH@;
float3 rest = float3(LP.y, LP.z, -LP.x) * 0.01;                              // metres: x right, y up, z to the tail
float sz = max(length(Ez), 1e-6);
float3 nr = normalize(float3(dot(Nw, Ey), dot(Nw, Ez), -dot(Nw, Ex)));       // the normal in the bird's own axes
// ---- the body
float s = rest.z / @LEN@ + @PIVOT@, sc = saturate(s);
int n = Far > 1.5 ? 10 : Far > 0.5 ? 20 : 80;
float fn = float(n);
int i = min(int(floor(sc * fn)), n - 1), j = min(int(floor(@PIVOT@ * fn)), n - 1);
pg.walk(i, j, n);
float fi = sc * fn - i, fj = @PIVOT@ * fn - j;
float a = lerp(pg.a0, pg.a1, fi), e = lerp(pg.e0, pg.e1, fi);
float3 T = pg.tangent(a, e), N = float3(cos(a), 0.0, -sin(a)), B = float3(-sin(a) * sin(e), cos(e), -cos(a) * sin(e));
float3 mid = (lerp(pg.p0, pg.p1, fi) - lerp(pg.q0, pg.q1, fj)) * (@LEN@ / fn) + T * ((s - sc) * @LEN@);
float3 body = mid + N * rest.x + B * rest.y;
float3 bodyN = N * nr.x + B * nr.y + T * nr.z;
// ---- a limb
float part = VC.r, hold = VC.g;
float3 pos = body, nrm = bodyN;
if (part > 0.125 && part < 0.625) {                                          // a wing: Part = (e, c), More = (h, hold)
	float sg = part < 0.375 ? -1.0 : 1.0;
	float4 w = sg < 0.0 ? WL : WR;
	float f0 = w.x * @FLAP@, f1 = w.y * @FLAP@, S = w.z * @SWEEP@, t0 = w.w * @TWIST@, t7 = (sg < 0.0 ? T7.x : T7.y) * @TWIST@;
	float ew = Part.x, u = saturate(ew), f = f0 + (f1 - f0) * u, m = 0.5 * (f0 + f), d = 0.5 * (f - f0);
	float k = abs(d) > 1e-4 ? ew * sin(d) / d : ew * (1.0 - d * d / 6.0);
	float3 line_ = HG * float3(sg, 1.0, 1.0) + @REACH@ * float3(sg * cos(S) * cos(m) * k, cos(S) * sin(m) * k, sin(S) * ew);
	pg.blade(sg, f, S, t0 + (t7 - t0) * min(u / 0.7, 1.15));
	float3 limb = line_ + pg.chord * Part.y + pg.nor * More.x;
	float3 sp = pg.span, ch = pg.chord, no = pg.nor;                          // the normal: as the blade has turned from where it lies in the mesh
	pg.blade(sg, RW.x, RW.y, RW.z);
	float3 limbN = sp * dot(nr, pg.span) + ch * dot(nr, pg.chord) + no * dot(nr, pg.nor);
	hold = More.y;
	pos = limb * (1.0 - hold) + body * hold;
	nrm = limbN * (1.0 - hold) + bodyN * hold;
} else if (part >= 0.625) {                                                  // a foot: Part = (l, a), More = (h, a folded)
	float sg = part < 0.875 ? -1.0 : 1.0;
	float t = (sg < 0.0 ? Legs.x : Legs.y) * @LEG@, web = saturate(sg < 0.0 ? Legs.z : Legs.w);
	float3 dn = float3(0.0, -sin(t), cos(t)), upw = float3(0.0, cos(t), sin(t));
	float x = Part.x < 0.0261 ? Part.y : Part.y * web + More.y * (1.0 - web);
	float3 limb = HP * float3(sg, 1.0, 1.0) + Part.x * dn + More.x * upw + float3(x, 0.0, 0.0);
	float3 limbN = float3(nr.x, nr.y * cos(t) - nr.z * sin(t), nr.y * sin(t) + nr.z * cos(t));    // turned about x as the leg is swung
	pos = limb * (1.0 - hold) + body * hold;
	nrm = limbN * (1.0 - hold) + bodyN * hold;
}
float3 o = (pos - rest) * 100.0;                                             // cm on the bird of 65 cm; the axes carry its scale
float3 nw = Ey * nrm.x + Ez * nrm.y - Ex * nrm.z;
Nrm = nw / max(length(nw), 1e-6);
return Ey * o.x + Ez * o.y - Ex * o.z;
#endif
