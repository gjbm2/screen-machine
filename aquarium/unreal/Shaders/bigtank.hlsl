// The big tank's water, shared by its materials (bigtank_*.hlsl). Metres in Unreal's axes (x into the tank from the glass, y right, z up)
// unless a name says cm. Capitals between at-signs are filled in by aq_bigtank.py from bigtank_tank.py; nothing here reads the reef's numbers.
struct BIGTANK {
	// the water between the glass and a point (cm): the room side of the near plane is air
	float path(float3 wp, float3 cam, float3 fwd, float near_cm) {
		float3 r = wp - cam;
		float d = length(r);
		return max(d - near_cm * d / max(dot(r, fwd), 1e-3), 0.0) * 0.01;
	}
	// the fog takes every colour at the clearest one's rate; this is the rest
	float3 tint(float path_m) { return exp(-(float3(@BT_LOSS@) - @BT_LOSS_FOG@) * path_m); }
	// the water's own light by sight line: it darkens fast below level (the deep), brightens above it (the lit water under the lamps), and has a
	// broad pool of lamplight ahead. BT_VEIL: the two rates and the pool
	float3 veil(float3 dir) {
		float ahead = max(dir.x, 0.2), up = clamp(dir.z / ahead, -0.6, 0.6), across = (dir.y / ahead + 0.05) / 0.28;
		float3 v = float3(@BT_VEIL@);
		return float3(@BT_WATER@) * max(1.0 + (up < 0.0 ? v.x : v.y) * up + v.z * exp(-across * across), 0.10);
	}
	// where the lamps stand over the water: broad pools 0..1 that do not move. q: metres, at the surface (a point below is carried up the light)
	float lamps(float2 q) {
		float2 l = q * float2(0.26, 0.30) + float2(3.7, 1.1);
		return smoothstep(0.38, 0.70, noise(l) * 0.7 + noise(l * 2.3 + 5.0) * 0.3);
	}
	// The tank is lit as the big ones are: spots over the front few metres, and behind them only a weak flood, so the back falls off into the dark.
	// 1 under the spots, 0 far back (x: metres in from the glass). BT_FRONT: where they end, where the dark begins
	float front(float x) { float2 f = float2(@BT_FRONT@); return 1.0 - smoothstep(f.x, f.y, x); }
	// (a whole number again first: else the compiler folds the callers' + 1 into the multiplication, the two sides of a lattice line get hashes that differ
	// by a rounding, which this makes a hundredth, and a shaft had a faint upright step there)
	float hash(float2 p) { p = floor(p + 0.5); float3 q = frac(p.xyx * 0.1031); q += dot(q, q.yzx + 33.33); return frac((q.x + q.y) * q.z); }
	float noise(float2 p) {
		float2 i = floor(p), f = frac(p);
		f = f * f * (3.0 - 2.0 * f);
		return lerp(lerp(hash(i), hash(i + float2(1, 0)), f.x), lerp(hash(i + float2(0, 1)), hash(i + float2(1, 1)), f.x), f.y);
	}
	// How lively the water's skin is over a place just now, 0..1, a stretch of 2 or 3 m rising and dying in 4 to 12 s, the next one never with it. The
	// surface's ripples, the net of light and the shafts all read this one, on one clock: a stretch that glitters has its shafts below it. Two
	// noises that travel against each other, so the whole goes nowhere
	float lively(float2 q, float time) {
		float a = noise(q * 0.42 + time * float2(0.15, -0.07)), b = noise(q * 0.71 + float2(9.0, 4.0) - time * float2(0.10, 0.17));
		return smoothstep(0.22, 0.78, a * 0.55 + b * 0.45);
	}
	// The lamps' light `depth` metres under the surface point q (mean about 1): where it lands is q + bend * slope, so its density is one over
	// that map's determinant (as the reef's; these waves are the tank's own, short and low)
	float caustic(float2 q, float depth, float time) { return caustic(q, depth, time, 0.10); }
	// soft: what keeps a focus from being endless. Small, a thin bright line; large, a soft wide patch
	float caustic(float2 q, float depth, float time, float soft) {
		float bend = 0.25 * depth;
		float2 g = 0;
		float3 h = 0;
#define WAVE(kx, ky, a, w, ph) g += float2(kx, ky) * (a * cos(kx * q.x + ky * q.y - w * time + ph));
@BT_WAVES@
#undef WAVE
		float2 s = q - bend * g;
#define WAVE(kx, ky, a, w, ph) h -= float3(kx * kx, kx * ky, ky * ky) * (a * sin(kx * s.x + ky * s.y - w * time + ph));
@BT_WAVES@
#undef WAVE
		float det = (1.0 + bend * h.x) * (1.0 + bend * h.z) - bend * bend * h.y * h.y;
		return 1.0 / sqrt(det * det + soft);
	}
};
BIGTANK bt;
