// The terrarium's river turtle, its surface. In: UV (the sheet), BaseTex (sRGB), NormalTex (green up), RoughTex (linear, r); VC (r 1 on horn: shell and
// claws, 0 on skin; g 1 on the eyeballs); Posed (the normal the move shader turned, world, per vertex); Wet (x[39]: 1 just out of the water .. 0 dry);
// Lids (x[40]: 0 open .. 1 shut). Out: Nrm (world), Rough, Spec.
// The map's own relief is laid on the posed normal as a difference from the mesh's own (the mesh's tangent frame is the rest pose's: on a leg that has
// turned, the difference turns with it to first order).
float3 base = BaseTex.Sample(BaseTexSampler, UV).rgb;
float rough = RoughTex.Sample(RoughTexSampler, UV).r;
float3 tsn = UnpackNormalMap(NormalTex.Sample(NormalTexSampler, UV)).xyz;
float3 rest = normalize(Parameters.TangentToWorld[2]);
float3 relief = mul(tsn, Parameters.TangentToWorld) - rest;
float3 n = normalize(normalize(Posed) + relief);
float horn = VC.r, eye = VC.g;
// the lid: skin closes over the eyeball from above and below (the eyeball keeps its own colour where it is open)
float shut = saturate(Lids);
float3 lid = float3(0.050, 0.046, 0.034);
base = lerp(base, lid, eye * shut);
// wet: a film of water over horn and skin, darker and glossy; it dries over minutes (the world sends it)
float w = saturate(Wet);
base *= 1.0 - 0.42 * w * (0.6 + 0.4 * horn);
rough = lerp(rough, 0.10 + 0.25 * rough, w);
rough = lerp(rough, 0.06, eye * (1.0 - shut));
n = normalize(lerp(n, normalize(Posed), 0.5 * w));                    // the water's film smooths the small relief
Nrm = n * Parameters.TwoSidedSign;
Rough = rough;
Spec = 0.5;
return base;
