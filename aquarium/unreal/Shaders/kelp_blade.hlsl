// A kelp blade's skin (aquarium/tools/kelp_plant_skin.py made its maps; kelp_plant.py and kelp_engine.py its mesh). Light passes through a blade by its
// thickness: what gets through one sheet is exp(-@ABSORB@) in red, green and blue, so a single blade glows gold, a stack of them is brown, a column's heart is
// nearly black. The engine's two-sided foliage takes Sss as the colour of the light from behind.
// Inputs: UV (UV0: the maps, all five kinds side by side), VC (vertex colour: rgb its tint / @TINT@, a its share of the map's thickness / 2),
// ColTex (colour, sRGB, and where the blade is), ThickTex (red: thickness 0..1 = 0..4 sheets; green: relief), NrmTex (the relief, tangent space).
// Returns the base colour. Sss: the light through it; Nrm: tangent-space normal; Rough; Mask: where the blade is.
float4 c = ColTex.Sample(ColTexSampler, UV);
float3 tint = VC.rgb * @TINT@;
float sheets = ThickTex.Sample(ThickTexSampler, UV).r * 4.0 * (VC.a * 2.0);
Sss = exp(-sheets * float3(@ABSORB@)) * saturate(tint);
float3 n = NrmTex.Sample(NrmTexSampler, UV).xyz * 2.0 - 1.0;
Nrm = normalize(float3(n.xy * @RELIEF@, n.z));
Rough = @ROUGH@;
Mask = c.a;
return c.rgb * tint;
