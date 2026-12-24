// The water round the bubbles from a few numbers, for a scene that has no open_water.hlsl (a tank, a film): goes before bubbles_light.hlsl.
//   Top  light from straight above, just under the surface; w: how clear of it the rest is (the edge of the bright round window, 0.66 for a flat surface)
//   Side the water's own light, level; Deep the same from below; Loss what a metre takes (rgb).
struct SMBubbleWater {
	float4 Top, Side, Deep, Loss;
	float3 own(float3 d) { return lerp(Side.rgb, Deep.rgb, saturate(-d.z * 1.4)) * (1.0 + 1.6 * saturate(d.z)); }
	float3 room(float3 d, float deep) { return own(d) + Top.rgb * smoothstep(Top.w - 0.16, Top.w + 0.16, d.z) * exp(Loss.rgb * -deep); }
	float3 through(float3 c, float3 d, float path) { float3 t = exp(Loss.rgb * -path); return c * t + own(d) * (float3(1.0, 1.0, 1.0) - t); }
};
SMBubbleWater bw;
bw.Top = Top; bw.Side = Side; bw.Deep = Deep; bw.Loss = Loss;
#define BB_ROOM(dir, depth) bw.room(dir, depth)
#define BB_THROUGH(colour, dir, path) bw.through(colour, dir, path)
