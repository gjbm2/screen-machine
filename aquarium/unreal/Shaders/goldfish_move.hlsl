// A fancy goldfish's own movement in the straight fish, before fins_move.hlsl does its rowing side fins: put in at its OWN place. The body never bends. What moves is
// the short stalk with the double tail on it, the mouth, the limp top fin and the fins under the belly. aquarium/tools/goldfish_fish.py runs this very text
// for its pictures and films, and checks the fans against the pieces that push the water (aquarium/service/world/goldfish_body.py).
// In, beside fins_move's own: Own (the mouth, 0 shut .. 1 a round O; the stalk's swing, rad, + to its right; how far the fans trail behind it, rad; how far they
// are open, 0..1), Wave (turns: the tail's beat, for the ripple that runs down the thin edges).
// The cloth, body lengths, how far a point is from where a stiff fin has it, + to its right: SoftA, SoftB, SoftC, SoftD, SoftE, twenty numbers in the record's order
// (left fan: five rays half way out, the upper edge first, then their five ends; the same for the right one), Top (the top fin's edge: front, middle, rear; and in w how far the water leans its belly fins to its right, rad:
// packed there because the fish's movement node may take 32 inputs at most).
// Tail (where the stalk begins to bend, from the snout; its length; the fans' length; half the angle they open to), Hang (the root's height; the tail's own line, rad; how far the lower rays hang out; the tan of the angle every ray opens outward as it goes back).
// The mesh: the two fans lie fully open; Part.x is, on the top, belly and under-tail fins, how far out a point is (0 the foot .. 1 the edge).
struct GOLD {
	float al, be, stalk, fan;
	float turned(float a) { return al * saturate(a / stalk) + be * max(a - stalk, 0.0) / fan; }
	// an arc of length t that sets out at angle g and has turned by k at its end: (sideways, along)
	float2 arc(float t, float g, float k) {
		float h = 0.5 * k, q = abs(h) > 1e-3 ? sin(h) / h : 1.0 - h * h / 6.0;
		return t * q * float2(sin(g + h), cos(g + h));
	}
	float2 along(float a) {
		if (a <= 0.0) return float2(0.0, a);
		float t = min(a, stalk), u = max(a - stalk, 0.0);
		return arc(t, 0.0, al * t / stalk) + arc(u, al, be * u / fan);
	}
	// a smooth line through four points, between the middle two: its height and its slope
	float2 through(float a, float b, float c, float d, float f) {
		float p1 = 0.5 * (c - a), p2 = 0.5 * (2.0 * a - 5.0 * b + 4.0 * c - d), p3 = 0.5 * (3.0 * (b - c) + d - a);
		return float2(b + f * (p1 + f * (p2 + f * p3)), p1 + f * (2.0 * p2 + f * 3.0 * p3));
	}
};
GOLD gf;
gf.al = Own.y + 0.6 * Own.z; gf.be = 0.4 * Own.z; gf.stalk = Tail.y; gf.fan = Tail.z;
float at_ = p.z + Body.x;                                                      // from the snout, body lengths
float beat_ = 6.2831853 * Wave;
if (Part.y > 3.5 && Part.y < 4.5) {                                            // ---- the two fans
	float sd = p.x > 0.0 ? 1.0 : -1.0, st = sin(Hang.y), ct = cos(Hang.y);
	float dy = p.y - Hang.x, dz = at_ - Tail.x;
	float zr = dy * st + dz * ct - Tail.y, yr = dy * ct - dz * st;             // along the tail's own line, past the stalk; and up from it
	float r = sqrt(zr * zr + yr * yr), xr = clamp(atan2(yr, zr) / Tail.w, -1.0, 1.0), low = 0.5 * (1.0 - xr);
	float skin = p.x - sd * r * (0.06 + 0.88 * pow(low, 1.2));                 // the sheet's own thickness (the mesh lies as a tent, its lateral only a measure of that)
	float th = xr * Own.w * Tail.w, a = r * cos(th), u = r * sin(th), k_ = 0.35 + 0.65 * Own.w, of_ = max(Own.w * Tail.w, 0.2);
	// a butterfly: the upper edges together, the lower ones hang out and down, and every ray opens outward as it goes back (Hang.z, Hang.w), so that from behind
	// each fan is seen broad, as the film's are
	float hang = 0.06 + Hang.z * pow(low, 1.2), dh = -0.6 * Hang.z * pow(max(low, 1e-3), 0.2);
	float wide = (r * hang + a * Hang.w * low) * k_, out_ = r / Tail.z;                 // the upper edge stays behind the top fin
	wide += 0.020 * out_ * out_ * sin(beat_ - 3.2 * xr + sd) * sd;
	wide += out_ * (0.040 * (1.0 - 2.4 * xr * xr) + 0.013 * sin(8.0 * xr + 1.3 * sd));      // the sheet is cupped, its edges curl in, and soft folds run out along it
	float fa = sd * k_ * (hang * cos(th) - dh * sin(th) / of_ + Hang.w * low + 0.5 * Hang.w * a * sin(th) / (max(r, 1e-3) * of_)), fu = sd * k_ * (hang * sin(th) + dh * cos(th) / of_ - 0.5 * Hang.w * a * cos(th) / (max(r, 1e-3) * of_));     // the butterfly's own slopes, back and up
	float lean = sd * (0.104 * cos(8.0 * xr + 1.3 * sd) - 0.064 * out_ * cos(beat_ - 3.2 * xr + sd) * sd) / (Tail.z * of_) + fu;
	// the cloth: its own two curves across the rays, and between them outward a curve that leaves the root straight
	float s_[20] = { SoftA.x, SoftA.y, SoftA.z, SoftA.w, SoftB.x, SoftB.y, SoftB.z, SoftB.w, SoftC.x, SoftC.y, SoftC.z, SoftC.w, SoftD.x, SoftD.y, SoftD.z, SoftD.w, SoftE.x, SoftE.y, SoftE.z, SoftE.w };
	float t_ = clamp(2.0 - 2.0 * xr, 0.0, 3.9999);
	int c1 = (int)t_, c0 = max(c1 - 1, 0), c2 = c1 + 1, c3 = min(c1 + 2, 4), h0 = sd > 0.0 ? 10 : 0, e0 = h0 + 5;
	float2 ha = gf.through(s_[h0 + c0], s_[h0 + c1], s_[h0 + c2], s_[h0 + c3], t_ - (float)c1);
	float2 en = gf.through(s_[e0 + c0], s_[e0 + c1], s_[e0 + c2], s_[e0 + c3], t_ - (float)c1);
	float q2 = out_ * out_, soft = (8.0 * ha.x - en.x) * q2 + (2.0 * en.x - 8.0 * ha.x) * q2 * out_;
	float turn = (2.0 * (8.0 * ha.x - en.x) * out_ + 3.0 * (2.0 * en.x - 8.0 * ha.x) * q2) / Tail.z;                         // its slope outward
	float side = -2.0 * ((8.0 * ha.y - en.y) * q2 + (2.0 * en.y - 8.0 * ha.y) * q2 * out_) / (max(r, 0.05) * max(Own.w * Tail.w, 0.2));     // and up across the rays
	side = clamp(lean + side, -2.5, 2.5); turn = clamp(turn + fa, -2.5, 2.5);
	float short_ = r / sqrt(r * r + soft * soft + 1e-6);                       // cloth bends, it does not stretch
	a *= short_; u = u * short_ + sd * 0.469 * soft; wide = wide * short_ + sd * 0.883 * soft;
	float2 l = gf.along(Tail.y + a);
	float g = gf.turned(Tail.y + a), sg = sin(g), cg = cos(g), w = sd * wide + skin;
	float x_ = l.x + cg * w, z_ = l.y - sg * w;
	p = float3(x_, Hang.x + z_ * st + u * ct, Tail.x - Body.x + z_ * ct - u * st);
	bx = normalize(float3(cg - turn * sg, -side, -sg - turn * cg));
	by = normalize(float3(0.0, 1.0, 0.0) - bx * bx.y); bz = cross(bx, by);
} else if (Part.y < 0.5 && at_ > Tail.x) {                                     // ---- the stalk: the end of the body goes round with the fans' root
	float a = at_ - Tail.x, g = gf.turned(a), sg = sin(g), cg = cos(g);
	float2 l = gf.along(a);
	p = float3(l.x + cg * p.x, p.y, Tail.x - Body.x + l.y - sg * p.x);
	bx = float3(cg, 0.0, -sg); bz = float3(sg, 0.0, cg);
} else if (Part.y > 1.5 && Part.y < 2.5) {                                     // ---- the top fin: limp, the water leans it over, more toward its rear
	float h = saturate(Part.x), a = saturate((at_ - 0.50) / 0.50);
	float d = Top.x * (1.0 - a) * (1.0 - 2.0 * a) + Top.y * 4.0 * a * (1.0 - a) + Top.z * a * (2.0 * a - 1.0) + 0.018 * sin(beat_ - 4.5 * a) * (0.3 + a);
	p.x += d * pow(h, 1.7);
	p.y -= 1.6 * d * d * h * h;
	float g = atan(5.5 * d * pow(h, 0.7));
	bx = float3(cos(g), -sin(g), 0.0); by = float3(sin(g), cos(g), 0.0);
} else if (Part.y > 2.5 && Part.y < 3.5) {                                     // ---- the small pair under the tail: they go half way with the stalk
	float h = saturate(Part.x), g = 0.35 * gf.al * h;
	p.x += 0.10 * h * sin(g) * 2.0 + 0.012 * h * h * sin(beat_ - 1.4);
} else if (Part.y > 5.5) {                                                     // ---- the belly fins: held out, their edges soft
	float h = saturate(Part.x), sd = p.x > 0.0 ? 1.0 : -1.0;
	p.x += h * h * (0.030 * sin(beat_ * 0.5 + 1.2 * sd) + 0.05 * sin(Top.w));
	p.z += 0.020 * h * h * sin(beat_ * 0.5 + 2.0 + sd);
} else if (Part.y < 0.5 && at_ < 0.10) {                                       // ---- the mouth: the mesh has it wide open and pushed out; shut, the lips are drawn in and lie together
	float shut = 1.0 - saturate(Own.x), dy = p.y + 0.045, q = sqrt(p.x * p.x / 0.0082 + dy * dy / 0.0040);
	float near = 1.0 - smoothstep(0.80, 1.90, q);
	if (VC.r > 0.5) near = 1.0;                                                // its inside goes with the lips
	p.y = -0.045 + dy * (1.0 - 0.84 * shut * near);
	p.x *= 1.0 - 0.10 * shut * near;
	p.z += 0.030 * shut * near;
}
