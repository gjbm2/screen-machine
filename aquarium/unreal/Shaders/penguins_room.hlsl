// The rock wall that each TV is the face of, and the worn rim round the opening: in the room's air, outside the water. Lit as aquarium/tools/penguins_look.py
// (Porthole.picture) lights them: by the pool through the glass (the vertex colour: how much of the glass's light falls on that point, penguins_window.glow), raked by
// the relief toward the glass, more on the lower rim; and by a dim warm lamp in the ceiling. Unlit: what it gives is its colour.
// In: UV (UV0), VC (rgb the glow), LP (cm, the mesh's own place: x into the pool, y right, z up; the origin is the TV's middle on its face: the opening's middle is 10 cm above Glass),
// Nw (the mesh normal, world; the wall is never turned, so world is its own), C, N (texture objects), Shine (rgb the pool's light seen through the middle of the glass),
// Room (x how much light in the room, y the glass's throw sideways (GLOW), z 1 on the rim, 0 on the wall, w the rim's own glow from the pool), Glass (x, y, z: cm from the origin to the glass's middle less 10 cm, local).
// N is a normal map (BC5): a raw sample is x, y in 0..1 and z 0, so it is unpacked; the import flips its green (aq_import, for glTF's maps), and
// penguins_window.tilt's maps are already y down the rows, so y is turned back: nm is the map's own (x along u, y along v, z out). Before 25 Dec, 20:30 the raw
// sample was used, which laid every normal in the surface: the lamp never saw the relief and the rim had a gradient round it (engine.md, run 6).
float3 c = C.Sample(CSampler, UV).rgb, nm = UnpackNormalMap(N.Sample(NSampler, UV)).xyz * float3(1.0, -1.0, 1.0);
c = lerp(c, C.SampleBias(CSampler, UV, 3.0).rgb, Room.z > 0.5 ? 0.55 : 0.30);  // the rim is smooth painted render in the picture: its pits softened; the wall's cracks less inked
float3 n = normalize(Nw);
float3 t = normalize(float3(0.0, 1.0, 0.0) - n * n.y), b = cross(n, t);          // the wall: u to the right, v down
if (Room.z > 0.5) {                                                               // the rim: u round it anticlockwise as the room sees it, v in toward the glass
    float2 d = float2(LP.y, LP.z - Glass.z - 10.0);
    d = d / max(length(d), 1e-3);
    t = float3(0.0, -d.y, d.x);
    t = normalize(t - n * dot(t, n));
    b = cross(t, n);
}
float3 m = normalize(n * nm.z + t * nm.x + b * nm.y);
float3 way = normalize(Glass.xyz - LP);
float rake = saturate(dot(m, way)) / max(saturate(dot(n, way)), 0.22);
float bright = VC.r * clamp(rake, 0.15, 2.6);
bright *= Room.z > 0.5 ? 1.0 + 0.55 * clamp(-(LP.z - Glass.z - 10.0) / 55.0, -0.4, 1.0) : 1.0;     // the floor throws more up than the surface throws down
// the rim carries the pool's light all over, as the owner's picture of London's window shows it (the thick acrylic's edge, nearly as bright as the water, a
// little more toward the glass): Room.w, 0 on the wall
bright = max(bright, Room.w * lerp(0.62, 1.0, saturate(LP.x / max(Glass.x, 1.0))) * (0.85 + 0.15 * saturate(dot(m, way))) * lerp(0.25, 1.0, saturate(1.0 + n.x)));
// (the last: the lip that faces the room sees little of the glass; there the room's warm lamp shows its ochre as in the picture)
float over = saturate(dot(m, float3(-0.50, 0.22, 0.84)));                                              // the ceiling's lamp, raking down the wall (x room: toward the viewer)
float3 lamp = Room.x * (0.18 + 1.45 * over) * float3(1.0, 0.90, 0.80);
lamp *= Room.z > 0.5 ? 0.25 : 1.0;                                                                      // the rim stands back in the bore, out of most of the lamp's light
return c * (bright * Shine.rgb * Room.y + lamp);
