// The questions that bigtank_shark_skin.hlsl asks of the big tank's water (bigtank.hlsl), answered by the open ocean's (`ow`, which stands in front of this).
// The daylight lost on the way down goes with the loss on the way to the glass: the shark's colour takes both at one place.
struct BIGTANK {
	OpenWater w;
	float3 day;
	float path(float3 wp, float3 cam, float3 fwd, float near_cm) { return w.water_path(wp, cam, fwd, near_cm); }
	float3 tint(float path_m) { return w.tint(path_m) * day; }
	float3 veil(float3 dir) { return w.veil(dir); }
	float lamps(float2 q) { return 0.5; }
	float front(float x) { return 1.0; }
};
BIGTANK bt;
bt.w = ow;
bt.day = ow.sunk(ow.depth(WP * 0.01));
