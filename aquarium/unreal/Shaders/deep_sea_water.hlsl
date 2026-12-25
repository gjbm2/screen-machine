// The deep sea's water and lamps, as aquarium/tools/deep_sea_sketch.py has them (lamplight; the films draw with it): each lamp a gaussian cone, its light
// falling off as the square of the distance and lost in the water on the way, red first. The engine's own lights and fog do the rest (aq_deep_sea.py):
// this is for what they cannot do, the clear animals that only add their light, and the colour the water takes out on the way from a lamp and to the eye.
// Scene metres: x right, y up, z toward the viewer; Unreal's cm turn into them by scene(). The lamps: one line each, written by aq_deep_sea.water_code.
struct DSW {
	float3 scene(float3 wp) { return float3(wp.y, wp.z, -wp.x) * 0.01; }
	float3 lamp(float3 p, float3 at, float3 way, float half_deg, float power) {
		float3 d = p - at;
		float r = max(length(d), 1e-4);
		float off = degrees(acos(clamp(dot(d / r, way), -1.0, 1.0))) / half_deg;
		return power * exp(-0.693 * off * off) / max(r * r, 0.02) * exp(-(@ABSORB@ + @SCATTER@) * r);
	}
	// the light arriving at p (scene metres) from every lamp, before the lamps' own level
	float3 arrive(float3 p) {
		float3 a = float3(0.0, 0.0, 0.0);
@LAMPS@
		return a;
	}
	// metres of water between the pane's sea face and wp along the eye's line (cm both): the eye stands in the room, 2.5 m of air before the glass
	// (engine stage, round 3: counted as water, it took nearly all the red out of the anglerfish at 1 m and left it grey)
	float beyond(float3 wp, float3 cam) { return length(wp - cam) * 0.01 * saturate((wp.x - @SEA_X@) / max(wp.x - cam.x, 1e-3)); }
	// what the water takes out over `path` metres, beyond the engine's fog (which takes the least of the three colours, grey)
	float3 tint(float path) { return exp(-(@ABSORB@ - @ABSORB_LEAST@) * max(path, 0.0)); }
};
