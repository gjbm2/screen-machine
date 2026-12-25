// A Humboldt penguin's skin, at a pixel: its maps (aquarium/tools/penguins_bird_skin.py: T_Penguins_Body_<look>_C, _N, _M; T_Penguins_Limbs_C, _N, _M), its flipper band,
// and the air in its coat (bubbles_coat.hlsl's answer). The wet look and the water in front are aq_open_water's (W.wet) and the engine's fog.
// In: UV (UV0), VC (the vertex colour: b which map, 0 the body's, .5 the limbs', 1 the band: the limbs' map times the bird's band; a the soft shade in a joint's fold),
// Moved (the moved normal, world: penguins_move.hlsl's), WP (the pixel's place in the world), Nose (the instance's nose axis, world), Seed (0..1), Coat (how much of the skin is covered by air, 0..1),
// Band0 .. Band5 (the zoo's band colours; the bird's is picked by its seed), BodyC/BodyN/BodyM and LimbsC/LimbsN/LimbsM (texture objects).
// _M: r roughness, g relief, b where the coat of air sits. Out: the colour (return), Nrm (world), Rough, Spec, Ao.
// In a joint's skin (a limb's point that goes partly with the body: 0 < hold < 1) the moved normal is a blend of two turned normals and can be far from the
// surface's (aquarium/tools/penguins_move_check.py: 15 % of those points over 30 degrees): there the face's own normal, from the place's slopes, is taken instead.
bool limb = VC.b > 0.25;
float3 c = limb ? LimbsC.Sample(LimbsCSampler, UV).rgb : BodyC.Sample(BodyCSampler, UV).rgb;
// the normal maps are BC5: unpacked (a raw sample is x, y in 0..1, z 0: before 25 Dec, 20:30 that tilted every normal ~26 degrees the same way), and their
// green turned back from the import's flip, so nm is the map's own (penguins_bird_skin._tilt: x along u, y along v)
float3 nm = UnpackNormalMap(limb ? LimbsN.Sample(LimbsNSampler, UV) : BodyN.Sample(BodyNSampler, UV)).xyz * float3(1.0, -1.0, 1.0);
float3 mk = limb ? LimbsM.Sample(LimbsMSampler, UV).rgb : BodyM.Sample(BodyMSampler, UV).rgb;
float k = floor(frac(Seed) * 6.0);
float3 band = k < 0.5 ? Band0.rgb : k < 1.5 ? Band1.rgb : k < 2.5 ? Band2.rgb : k < 3.5 ? Band3.rgb : k < 4.5 ? Band4.rgb : Band5.rgb;
if (VC.b > 0.75) c *= band;
// the relief: the map's tangents taken as round the body and along it (the map's v runs from bill to tail), about the moved normal
float3 n0 = normalize(Moved);
float3 face = cross(ddy(WP), ddx(WP));
face = face / max(length(face), 1e-8);
face = dot(face, n0) < 0.0 ? -face : face;
float joint = VC.r > 0.125 ? saturate(6.0 * VC.g * (1.0 - VC.g)) : 0.0;
n0 = normalize(lerp(n0, face, joint));
float3 along = Nose - n0 * dot(Nose, n0);
along = along / max(length(along), 1e-5);
float3 round_ = cross(n0, along);
Nrm = normalize(n0 + 0.7 * (nm.x * round_ - nm.y * along));
float air = saturate(Coat) * (limb ? 0.4 : 1.0);
Rough = lerp(mk.r, 0.25, air);
Spec = lerp(0.5, 0.6, air);
Ao = saturate(VC.a);
return lerp(c, float3(0.48, 0.55, 0.58), air);
