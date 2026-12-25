// The bed as it really lies (25 Dec, run 6): its top in low heaps over the plane `TS.bed`, as gravel that fish dig and water stirs lies (the empty
// tank's film, B11, B12), so that its outline against the back wall and its section at the front glass undulate. Light alone could not show it: from
// a standing eye the bed is seen nearly edge on, and the film's heaps show by their outline and by the grains' foreshortening.
// The bed's box (tank_shell_export.py, `bed`) stands the highest heap over the plane. Here each line of sight is followed from where it enters the box
// to where it first meets the heaps, and the pixel is moved there: its place and face for tank_shell_solid.hlsl (which follows, and draws the grains
// there as on the flat bed), and its depth (Depth, cm further on), so that the mirrors, the water's colour and the shadows of things find it where it
// is. A line of sight that leaves the box by the back wall before it meets the heaps is not the bed's (Mask 0): the wall behind shows.
// A face that faces the eye below the heaps is the bed's own (its section at the glass).
// Inputs as the solid's, and Look (from the pixel to the eye, the world's) and Fwd (the view's forward). Outputs as the solid's, and Mask, Depth
// and Cast: the box's top casts no shadow (Cast 0; the material gives it in the shadow pass only), so that the heaps under it are lit.
struct TSBED {
	// TS.HEAPS: height, length (m), way across (radians from x towards z), phase. At the true place (x, z): the height over the plane, and its slopes
	float heap(float2 q, out float2 g) {
		float h = 0.0;
		g = 0.0;
		for (int i = 0; i < 4; i++) {                                          // no array: a Custom node's is all zeros
			float4 hp = i == 0 ? float4(0.0055, 0.47, 0.94, 1.3) : i == 1 ? float4(0.0040, 0.33, -0.96, 4.1) : i == 2 ? float4(0.0022, 0.21, 1.31, 2.2) : float4(0.0011, 0.12, -0.26, 5.0);
			float2 w = float2(cos(hp.z), sin(hp.z)) * (6.2831853 / hp.y);
			float ph = dot(w, q) + hp.w;
			h += hp.x * (1.0 + sin(ph));
			g += hp.x * cos(ph) * w;
		}
		return h;
	}
	// how far the drawn point p stands over the heaps (negative: in them); h: the heaps' scale, s0: the bed at the glass, rise: its climb a metre back (drawn), Dk: the drawn depth
	float over(float3 p, float h, float s0, float rise, float Dk) {
		float2 g;
		return p.y - s0 - rise * clamp(-p.z, 0.0, Dk) - h * heap(float2(p.x, p.z * @TS_K@), g);
	}
};
TSBED tsbed;
#define TS_BED 1
float tsBedScale = saturate((Data.w - 2.0) / 0.25);
Mask = 1.0;
Depth = 0.0;
Cast = ts.dir(N).y > 0.5 ? 0.0 : 1.0;
{
	float3 q0 = ts.drawn(WP), d = normalize(ts.dir(-Look));
	float Dk = ts.Box.z / @TS_K@, s0 = ts.Bed.x, rise = (ts.Bed.y - ts.Bed.x) / max(Dk, 1e-3);
	float f0 = tsbed.over(q0, tsBedScale, s0, rise, Dk), t = 0.0;
	if (f0 > 0.0) {
		float fall = -(d.y + rise * d.z);                                    // how fast the line of sight sinks towards the plane, a metre along it
		float end = min(f0 / max(fall, 0.02) + 0.002, 1.0);                     // by here it has met the plane, so the heaps too
		float dt = end / 24.0, ta = 0.0, fa = f0, tb = end, fb = -1.0;
		for (int i = 1; i <= 24; i++) {
			float tc = dt * i, fc = tsbed.over(q0 + d * tc, tsBedScale, s0, rise, Dk);
			if (fc <= 0.0) { tb = tc; fb = fc; break; }
			ta = tc; fa = fc;
		}
		for (int k = 0; k < 3; k++) {                                          // where between the last two it crossed
			float tc = ta + (tb - ta) * fa / max(fa - fb, 1e-7), fc = tsbed.over(q0 + d * tc, tsBedScale, s0, rise, Dk);
			if (fc > 0.0) { ta = tc; fa = fc; } else { tb = tc; fb = fc; }
		}
		t = ta + (tb - ta) * fa / max(fa - fb, 1e-7);
		float3 p = q0 + d * t;
		if (p.z < -Dk) Mask = 0.0;                                               // it went on into the back wall: the wall shows
		// past an end it goes on, under the end pane's mirror as the flat bed's box did: clipped there, the plain scene under a glass end was empty, and
		// the end mirror, which reads the picture's depth, showed a pale wedge of back wall in the bed (r9). A painted end hides it by its depth
		float2 g;
		tsbed.heap(float2(p.x, p.z * @TS_K@), g);
		float3 n = normalize(float3(-tsBedScale * g.x, 1.0, (ts.Bed.y - ts.Bed.x) / ts.Box.z - tsBedScale * g.y));     // the true surface's: y = plane + heaps over x and the true z
		WP = ts.undrawn(p);
		N = ts.undir(n);
		Depth = 100.0 * t * max(dot(-Look, Fwd), 0.0);
	}
}
