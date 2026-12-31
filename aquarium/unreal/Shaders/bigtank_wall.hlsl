// The back wall: what the water would look like if it went on as it is behind the spots (BT_BEHIND), so that the wall is not seen; BT_WALL times
// that, the water in front of it being clearer than its colour says (a show tank: the far colour is the lit wall, not a fog). Less at its foot
// (BT_FOOT: the floor, the share there, how high that reaches), where the floor's far edge meets it. Inputs: WP, Cam, Fwd, Near.
float3 foot = float3(@BT_FOOT@);
return bt.veil(normalize(WP - Cam)) * bt.tint(bt.path(WP, Cam, Fwd, Near)) * (float3(@BT_BEHIND@) * @BT_WALL@) * lerp(foot.y, 1.0, smoothstep(foot.x, foot.x + foot.z, WP.z * 0.01));
