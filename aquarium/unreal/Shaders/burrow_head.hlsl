// The burrow's sand, before sand.hlsl: the same sand, so that nobody sees where the mesh ends. What the mesh says goes into what sand.hlsl reads:
// crest and grit as the open sand has them, the hole dark. Pushed sand carries its grains along. Place: (lift, how deep in the hole, stone, 0).
float3 mouth = normalize(Ex);
WP -= Ex * (Tell.w * Tell.z);
VC.rgb = float3(0.62, saturate(0.42 + 0.35 * Tell.z), lerp(1.0, 0.02, smoothstep(0.02, 0.75, Place.y)));
