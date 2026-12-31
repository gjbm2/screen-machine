// The pool's floor, rocks, grille and inlet at a pixel (aquarium/tools/penguins_window.py made their maps): the colour times its tone, the relief, the roughness.
// The water's light on them is the engine's (the sun's light function, the sky) and aq_open_water's W.wet; nothing in here moves.
// In: UV (UV0), Tile (x how many repeats of the map a unit of UV), Tone (rgb the colour's tint), C, N, M (texture objects: colour, tangent normal, r roughness).
// Out: the colour (return), Nrm (tangent space), Rough.
float2 at = UV * Tile.x;
// N is a normal map (BC5): a raw sample is x, y in 0..1 and z 0 (before 25 Dec, 20:30 it was used so, which laid the normal in the surface), so it is unpacked;
// penguins_window.tilt's maps are y down the rows, Unreal's own way, and the import flipped their green (for glTF's maps): y is turned back.
Nrm = normalize(UnpackNormalMap(N.Sample(NSampler, at)).xyz * float3(1.0, -1.0, 1.0));
Rough = M.Sample(MSampler, at).r;
return C.Sample(CSampler, at).rgb * Tone.rgb;
