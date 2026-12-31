// The terrarium's still things (ground, litter, wood, rock, walls, leaves, moss): their maps, wet under the water and a little above it.
// In: UV (the maps' coordinates), BaseTex (sRGB colour), NormalTex (normal, green up), RoughTex (linear: roughness in r), WP (the world, cm, where it is
// drawn), Water (the two enclosures' water levels, z, cm, and their middles, y, cm: tank_shell.json's squash), Gain (x: the colour's gain, y: how much light comes through a
// thin leaf), Skirt (the ground's section against the front glass: x where it begins in V, y its height, m; z 1 on, 0 for every other map), Level (the
// lamps' level, MPC_TankShell.Lamp). Out: Nrm (world), Rough, Sss (light through a leaf), Glow.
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
// the section against the glass (28 Dec, near black over a quarter of the left TV): the lamps stand above and behind it and the bank's own top shades it
// from them, but light comes down through the soil and the grains pressed on the glass, and the room's own light comes in through it: as much as the
// lamps' level at the top edge, less every 8 cm down to a third of it, never black (the goldfish gravel's answer, aq_goldfish.GRAVEL)
float d = saturate((UV.y - Skirt.x) / max(1.0 - Skirt.x, 1e-4)) * Skirt.y;
Glow = Skirt.z * step(Skirt.x, UV.y) * Level * base * 0.8 * (0.35 + 0.65 * exp(-d / 0.08));
return base;
