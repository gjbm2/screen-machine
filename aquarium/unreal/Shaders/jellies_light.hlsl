// The light one sheet of a moon jelly gives off at one point: only ever added to what is there. A sheet seen edge on adds up along the line of sight.
// Inputs: N, Tell, Mid (jellies_place), UV0, UV1, WP, Eye, Front (1 where the outside faces the eye, else -1), Tint Body Glow (MPC_Jellies), and the
// material's vectors (jellies_export.py, LOOK). Needs jellies_noise.
NOISE k;
k.own = Tell.y;
int part = int(UV1.x + 0.5);
float3 to = WP - Eye, n = normalize(N);
float D = length(to), c = abs(dot(n, to * (1.0 / D))), lit = 0.8 + 0.35 * dot(n, float3(-0.25, -0.35, 0.90)), I = 0.0;
float fx = fwidth(UV0.x), fy = fwidth(UV0.y), soft_ = saturate((WP.x * 0.01 - Depth.y) / Depth.z);
if (part <= 1) {
	float r = UV0.x, turn = UV0.y, t = turn * 6.2831853, fr = fx + 0.004 + 0.012 * soft_, aa = fy * 6.2831853 * r + 0.012 * soft_;
	float ct = cos(t), st = sin(t), e = k.edge(turn, Fold.y) - Fold.y * 0.014 * k.bumps(turn * 257.0, k.own + 3.0, 257.0);
	float body = 1.0 - smoothstep(e - 0.012 - fr, e + fr, r);
	float mott = 0.65 + 0.7 * k.bumps(ct * r * 9.0 + k.own * 7.0, st * r * 9.0, 4096.0), streak = 0.6 + 0.8 * k.bumps(turn * 289.0, r * 3.0 + k.own, 289.0);
	if (part == 0) I = Power.x * (0.026 + 0.03 * mott * r) * lerp(1.0, streak, r * 0.5) / sqrt(c * c + 0.07);
	else {
		float d = Power.y * (0.034 * mott + 0.075 * streak * smoothstep(0.35, 0.7, r) * (1.0 - smoothstep(0.8, 1.0, r))), can = 0.0;
		// canals: sixteen from the stomach's edge to the rim, each forking once. Only the nearest three can reach this point
		float near_ = floor(turn * 16.0 + 0.5);
		for (int q = -1; q < 2; q++) {
			float m = near_ + q, id = m - 16.0 * floor(m / 16.0), ph = id * 2.1 + k.own;
			float g = t - m * 0.3926991 + 0.035 * sin(9.0 * r + ph) + 0.03 * sin(23.0 * r + ph * 3.0);
			float s = 0.008 + 0.004 * sin(ph) + aa * 0.6, w = 0.009 / s * (0.5 + 0.5 * k.bumps(r * 14.0, ph, 4096.0)), x = g * r / s;
			can += w * exp(-x * x) * saturate((r - 0.42) * 5.0);
			float fork = smoothstep(0.55 + 0.08 * sin(ph), 0.92, r) * (0.075 + 0.03 * sin(ph * 5.0)), x0 = (g - fork) * r / s, x1 = (g + fork) * r / s;
			can += 0.5 * w * (exp(-x0 * x0) + exp(-x1 * x1)) * smoothstep(0.56, 0.72, r);
		}
		d += Power.z * 0.11 * can;
		// the rim: here thick, there hardly any
		float w = 0.010 + 0.012 * k.bumps(turn * 82.0, k.own + 9.0, 82.0), x = (r - e + w) / (w + fr * 0.5);
		d += Rim.z * exp(-x * x) * pow(k.bumps(turn * 107.0, k.own + 5.0, 107.0), 1.5);
		I = d / sqrt(c * c + 0.06);
		// four horseshoes, open towards the middle
		float four = floor(turn * 4.0), a = t - four * 1.5707963 - 0.7853982, wob = 0.02 * (k.bumps(turn * 119.0, r * 17.0 + four, 119.0) - 0.5);
		float dx = r - 0.33, dy = a * 0.33, R0 = sqrt(dx * dx + dy * dy) - 0.120 - 0.02 * sin(four * 2.3 + k.own) + wob, thick = 0.024 + fr * 0.5, thin = 0.010 + fr * 0.5;
		float ring = (exp(-R0 * R0 / (thick * thick)) * 0.6 + exp(-R0 * R0 / (thin * thin)) * 1.1) * smoothstep(0.225, 0.30, r * cos(a));
		I += Power.w * ring * (0.70 + 0.6 * k.bumps(turn * 214.0, r * 30.0 + k.own, 214.0)) / sqrt(c * c + 0.3);
		I += 0.12 * exp(-r * r / 0.060) * (0.5 + k.bumps(ct * r * 30.0, st * r * 30.0 + k.own, 4096.0));
	}
	I *= body * lit;
	// The gel between the two sheets glows through its whole thickness: every sheet adds or takes away its own distance, and what is left over all of
	// them is the way through. (Gel.w 0: for an engine that will not take light away, the same for a shell of even bend, from the skin alone.)
	// It glows more on the lamp's side: evenly more from one side of the animal to the other, which still adds up exactly along the line of sight.
	float x = (D - Tell.z) / Tell.w, here = dot(WP - Mid, float3(-0.25, -0.35, 0.90)) / Tell.w, along = dot(to, float3(-0.25, -0.35, 0.90)) / D;
	if (Gel.w > 0.5) I += Front * (part == 0 ? -1.0 : 1.0) * clamp(x * (1.0 + Gel.z * (here - 0.5 * x * along)), -2.0, 2.0) * Gel.y;
	else if (part == 0) {
		float h = Gel.x * pow(max(1.0 - r * r, 0.0), 0.75), b = 1.1 * c;
		I += Gel.y * (1.0 + Gel.z * here) * (b - sqrt(max(b * b - 2.2 * h + h * h, 0.0)));
	}
} else if (part == 3) {
	// a mouth arm: whole near the mouth, further on torn into streamers that end each at its own length
	float s = UV0.x, y = UV0.y * 2.0 - 1.0, q = abs(y), id = UV1.y * 7.0 + k.own, side = y > 0.0 ? 3.0 : -3.0;
	float torn = 0.4 + k.bumps(s * 26.0 + id, y * 2.5 + id, 4096.0), e = 1.03 - 0.58 * k.bumps(s * 17.0 + id, side + id, 4096.0) * smoothstep(0.16, 0.34, s), open_ = smoothstep(0.10, 0.75, s);
	float u = y * 2.6 + 0.55 * sin(s * 7.0 + id) + 0.35 * sin(s * 17.0 + id * 2.0) + id, fu = fy * 5.2 + fx * 9.0 + 0.04 * soft_;
	float lost = smoothstep(0.15, 0.60, fu), cell = lerp(abs(frac(u) - 0.5) * 2.0, 0.5, lost);     // where a fold squeezes the strips into a pixel or two: their mean, or each pixel hits another one, and there are dots
	float wd = lerp(1.1, 0.16 + 0.3 * k.bumps(floor(u) * 3.7 + id, s * 5.0, 4096.0), open_), strip = 1.0 - smoothstep(wd - 0.10 - fu, wd + 0.06 + fu, cell);
	strip = lerp(strip, lerp(1.0, 0.33, open_), lost);
	float gone = 1.0 - smoothstep(-0.12, 0.10, s - (0.5 + 0.55 * lerp(k.die(floor(u), id), 0.5, lost))), fq = 2.0 * fy, thin_ = max(0.07, 1.5 * fq), hem = (q - e + 0.07) / thin_;   // the hem never thinner than a pixel: dimmed instead, or it breaks into dots
	float body = (1.0 - smoothstep(e - 0.12 - fq, e + 0.02 + fq, q)) * lerp(1.0, strip * gone, open_ * 0.93);
	I = 0.062 * torn + 0.14 * (0.07 / thin_) * exp(-hem * hem) * torn * smoothstep(0.12, 0.32, s) + 0.085 * open_ * strip * (1.0 - cell) + 0.05 * exp(-s * 9.0);
	I *= Arm.z * smoothstep(0.0, 0.10, s + 0.05 * k.bumps(y * 4.0 + id, 2.0, 4096.0)) * (1.0 - 0.60 * s) * body * lit / sqrt(c * c + 0.05);
	I *= min(1.0, 0.25 / max(fq, 0.001));                                                        // a sheet seen so edge on that a few pixels hold all its width
} else {
	float v = (part == 4 ? UV0.x : UV0.y) * 2.0 - 1.0, v2 = v * v;                                 // a ribbon: the rim's line, or a thread, in its veil
	I = Tell.w * (max(1.0 - 16.0 * v2, 0.0) + Arm.w * (1.0 - v2) * (1.0 - v2));
}
return Tint.rgb * (clamp(I, -2.0, 4.0) * Tell.x * Body * Glow * Depth.w);
