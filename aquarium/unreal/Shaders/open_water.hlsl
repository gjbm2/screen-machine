// Open water by a scene's own numbers: how it takes colour, how it glows, what light reaches a depth. Put in front of every shader that
// aq_open_water.py makes, with the numbers of the scene file's `water` block where the names in at signs stand. The formulas began as the reef's (aq.hlsl).
// Metres in Unreal's axes (x into the scene, y right, z up; z 0 = the middle of the TVs) unless a name says cm.
// Light is counted as the reef counts it: a white card that faces the sun at z 0 has the sun's strength (2.3) and the light from all round on it.
struct OpenWater {
	float4 sun, sky;                     // the collection's: towards the sun under water and its level; the sky light's colour and level
	float clock;                         // the water's, seconds: it starts again every 3000 s and everything here fits into that

	float3 to_sun() { return normalize(sun.xyz); }
	float depth(float3 p) { return @OW_SURFACE@ - p.z; }
	float3 loss() { return float3(@OW_LOSS@); }
	float2 sun_foot(float3 p) { float3 s = to_sun(); return p.xy + s.xy * (depth(p) / s.z); }     // where the ray of sun through p came in

	// ---- looking through it
	// The water between the glass and a point: the room side of the near plane holds air.
	float water_path(float3 wp_cm, float3 cam_cm, float3 fwd, float near_cm) {
		float3 r = wp_cm - cam_cm;
		float d = length(r);
		return max(d - near_cm * d / max(dot(r, fwd), 1e-3), 0) * 0.01;
	}
	// The engine's fog removes every colour at the rate of the clearest one: this is the rest of the loss.
	float3 tint(float path) { return exp(-(loss() - @OW_FOG@) * (path - @OW_NEUTRAL@)); }
	// The light of endless water from a direction: in proportion brighter for every step up, each colour at its own rate; more towards the sun.
	float3 veil(float3 dir) {
		float3 s = to_sun();
		float3 c = float3(@OW_HAZE@) * exp(float3(@OW_UP@) * dir.z) * (1 + @OW_SIDE@ * dot(dir.xy, s.xy));
		return (c + float3(@OW_GLOW@) * sun.w * pow(saturate(dot(dir, s)), @OW_GLOW_TIGHT@)) * sky.rgb * sky.w;
	}
	// The same and, at a depth, what comes in through the surface, smeared by the waves: what a silver flank held that way shows.
	float3 room(float3 dir, float d) {
		float lobe = 1.5 * sun.w * pow(saturate(dot(dir, to_sun())), 12.0);
		return veil(dir) + (float3(@OW_ZENITH@) * smoothstep(0.52, 0.92, dir.z) * sky.rgb * sky.w + lobe) * daylight(d);
	}
	// For what the engine's fog does not reach (see-through things): a colour as it is seen through `path` metres.
	float3 through(float3 c, float3 dir, float path) { float3 t = exp(-loss() * path); return c * t + veil(dir) * (1 - t); }

	// ---- the light that comes down
	float3 daylight(float d) { return exp(-float3(@OW_DOWN@) * (max(d, 0) - @OW_SURFACE@)); }
	float dimming(float d) { return exp(-@OW_DOWN_GREY@ * (max(d, 0) - @OW_SURFACE@)); }           // the part of it that the sun's light itself carries
	float3 sunk(float d) { return daylight(d) / dimming(d); }                                      // and the part left to a thing's own colour

	// Light on a white matt thing with this normal, for what is not lit by the engine (and the floor's picture in the surface): from all round, and the sun
	// gathered by the waves (c: caustic(), or 1), at depth d. It copies what a lit material gets.
	float3 around(float3 n) {
		float up = 0.5 + 0.5 * n.z;
		return @OW_AMBIENT@ * (veil(n * 0.667) + (float3(@OW_ZENITH@) * 0.4 * up * up * sky.rgb * sky.w + 0.23 * sun.w * saturate(dot(n, to_sun()))) * daylight(@OW_SURFACE@));
	}
	float3 lit(float3 n, float d, float3 c) { return (around(n) + float3(@OW_SUNLIGHT@) * sun.w * saturate(dot(n, to_sun())) * c) * daylight(d); }

	// ---- its movement: how far the swell has carried the water at p from its place of rest, t seconds by the clock (the world's own trains)
	float3 carried(float3 p, float t) {
		float3 m = 0;
		float h = clamp(p.z - @OW_BED@, 0.0, @OW_SURFACE@ - @OW_BED@);
#define TRAIN(kx, ky, w, ph, a) { float k = sqrt(kx * kx + ky * ky), q = kx * p.x + ky * p.y - w * t + ph, e = exp(k * (h - (@OW_SURFACE@ - @OW_BED@))), f = exp(-2 * k * h); \
		m += float3(float2(kx, ky) / k * cos(q) * (1 + f), sin(q) * (1 - f)) * (a * e / (1 + exp(-2 * k * (@OW_SURFACE@ - @OW_BED@)))); }
@OW_TRAINS@
#undef TRAIN
		return m;
	}

	// ---- what is over the surface, seen from below through it: towards `dir` (in air) from the surface point `at`. A scene's own file can take its place.
	float3 above(float3 dir, float2 at) {
@OW_ABOVE@
	}

	float hash(float2 p) { float3 q = frac(p.xyx * 0.1031); q += dot(q, q.yzx + 33.33); return frac((q.x + q.y) * q.z); }
	float3 lum3(float3 c) { return dot(c, float3(0.2126, 0.7152, 0.0722)).xxx; }
@OW_SEA@
};
OpenWater ow;
ow.sun = Sun;
ow.sky = Sky;
ow.clock = Clock;
