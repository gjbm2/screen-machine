// The terrarium's still things (ground, litter, wood, rock, walls, leaves, moss): their maps, wet under the water and a little above it.
// In: UV (the maps' coordinates), BaseTex (sRGB colour), NormalTex (normal, green up), RoughTex (linear: roughness in r), WP (the world, cm, where it is
// drawn), Water (the two enclosures' water levels, z, cm, and their middles, y, cm: tank_shell.json's squash), Gain (x: the colour's gain, y: how much light comes through a
// thin leaf). Out: Nrm (world), Rough, Sss (light through a leaf).
float3 base = BaseTex.Sample(BaseTexSampler, UV).rgb * Gain.x;
float rough = RoughTex.Sample(RoughTexSampler, UV).r;
float3 tsn = UnpackNormalMap(NormalTex.Sample(NormalTexSampler, UV)).xyz;
// its own tank's water: the tank whose middle is nearer
float level = abs(WP.y - Water.z) <= abs(WP.y - Water.w) ? Water.x : Water.y;
float under = saturate((level - WP.z) / 0.5);
float damp = saturate(1.0 - (WP.z - level) / @DAMP@) * (1.0 - under);        // a band above the line that the water's ripples and splashes keep damp
float wet = max(under, 0.7 * damp);
// wet things are darker and glossier (water fills the surface's pores: the light that went in at a grazing angle stays in)
base *= 1.0 - 0.38 * wet;
rough = lerp(rough, rough * 0.35 + 0.08, wet);
tsn.xy *= 1.0 - 0.45 * wet;
Nrm = normalize(mul(tsn, Parameters.TangentToWorld)) * Parameters.TwoSidedSign;
Rough = rough;
Sss = base * Gain.y;
return base;
