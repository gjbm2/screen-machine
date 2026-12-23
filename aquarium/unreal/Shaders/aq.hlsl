// Shared by every aquarium material. Metres in Unreal's axes (x into the scene, y right, z up) unless a name says cm.
// Capitals between at-signs are numbers filled in by aquarium/unreal/Python/aq_materials.py.
struct AQ {
	float4 sun, sky;                                                          // the collection's Sun and Sky: one light for everything
	float3 to_sun() { return normalize(sun.xyz); }                             // under water, after refraction

	// ---- the sea surface: one set of travelling waves for the normals, the caustics and the rays
	float2 slope(float2 p, float t, float blur) {
		float2 g = 0;
		float b2 = -0.5 * blur * blur;
#define WAVE(kx, ky, a, w, ph) g += float2(kx, ky) * (a * exp((kx * kx + ky * ky) * b2) * cos(kx * p.x + ky * p.y - w * t + ph));
@WAVES@
#undef WAVE
		return g;
	}
	// The refracted sun's irradiance (mean 1) `depth` metres under the surface point `q`: where light from the surface
	// lands is q + depth * bend * slope, so its density there is one over that map's determinant. One step back to the
	// source, then the determinant; three bends for red, green and blue give the coloured edges.
	float3 caustic(float2 q, float depth, float t, float blur, float eps) {
		float bend = 0.25 * depth, b2 = -0.5 * blur * blur;
		float2 s = q - bend * slope(q, t, blur);
		float3 h = 0;
#define WAVE(kx, ky, a, w, ph) h -= float3(kx * kx, kx * ky, ky * ky) * (a * exp((kx * kx + ky * ky) * b2) * sin(kx * s.x + ky * s.y - w * t + ph));
@WAVES@
#undef WAVE
		float3 b = bend * float3(0.90, 1.0, 1.12);
		float3 det = (1 + b * h.x) * (1 + b * h.z) - b * b * h.y * h.y;
		return 1.0 / sqrt(det * det + eps * eps);
	}
	// The sun is a disc and the water is not clear, so the pattern softens with depth; and never finer than a pixel (path, m).
	float soft(float depth, float path) { return 0.012 + 0.004 * depth + path * 0.0009; }
	// The surface point the sun's ray through p (metres) came from.
	float2 sun_foot(float3 p) { float3 s = to_sun(); return p.xy + s.xy * ((@SURFACE_M@ - p.z) / s.z); }

	// ---- the water between the glass and a point (cm): the room side of the near plane holds air
	float water_path(float3 wp_cm, float3 cam_cm, float3 fwd, float near_cm) {
		float3 r = wp_cm - cam_cm;
		float d = length(r);
		return max(d - near_cm * d / max(dot(r, fwd), 1e-3), 0) * 0.01;
	}
	// The fog removes every colour at the rate of the clearest one; this is the rest of the loss, neutral at 2 m.
	float3 tint(float path) { return exp(-(float3(@SIGMA@) - @SIGMA_FOG@) * (path - 2.0)); }
	// The colour of endless water in a direction: bright above, deep below, brighter towards the sun.
	float3 veil(float3 dir) {
		float e = dir.z;
		float3 c = lerp(float3(@VEIL_LOW@), float3(@VEIL_MID@), smoothstep(-0.12, 0.12, e));
		c = lerp(c, float3(@VEIL_TOP@), smoothstep(0.08, 0.50, e));
		// the lower the sun, the more one side of the water outshines the other; none when it is overhead
		return c * sky.rgb * sky.w * (1 + 0.44 * dot(normalize(dir.xy + 1e-4), to_sun().xy));
	}

	// ---- small helpers
	float hash(float2 p) { float3 q = frac(p.xyx * 0.1031); q += dot(q, q.yzx + 33.33); return frac((q.x + q.y) * q.z); }
	float3 lum3(float3 c) { return dot(c, float3(0.2126, 0.7152, 0.0722)).xxx; }
	// Two-plane texture projection: the two axes the normal faces most.
	float4 biplanar(Texture2D tx, SamplerState ss, float3 p, float3 n) {
		float3 a = abs(n);
		float4 x = tx.Sample(ss, p.yz), y = tx.Sample(ss, p.xz), z = tx.Sample(ss, p.xy);
		float3 w = pow(a, 6);
		w /= w.x + w.y + w.z;
		return x * w.x + y * w.y + z * w.z;
	}
	// A height-map's normal through the same projection (rg = slope), bent onto the surface normal n.
	float3 bump(float2 sx, float2 sy, float2 sz, float3 w, float3 n) {
		return normalize(n - (float3(0, sx) * w.x + float3(sy.x, 0, sy.y) * w.y + float3(sz, 0) * w.z));
	}
	// Surge (u = A cos(k.x - phase), cm): how far the water at a point is carried along the wave now.
	float surge(float3 wp_cm, float4 s0, float phase, float lag) {
		return s0.z * cos(s0.w * dot(wp_cm.xy, s0.xy) - phase + lag);
	}
};
AQ aq;
aq.sun = Sun;
aq.sky = Sky;
