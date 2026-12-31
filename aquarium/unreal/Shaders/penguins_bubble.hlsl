// London Zoo's underwater viewing bubble, as somebody standing in front of the TV sees it (aquarium/handover/penguins.md, "The window, 27 Dec"): a post-process
// pass on the finished picture, before the bloom, at the screen's own size. The engine's camera (scene `eye`) stands close to the TV so that its picture takes in
// all the bubble bends the view to; this redraws the whole screen from the standing eye (`window.stand`): the rock wall, the ochre lip, the acrylic's pale aqua
// flange, and through the hemisphere the pool, each ray bent where it leaves the glass (air to water: Snell) and followed into the pool as far as the
// pool's surface or floor, so that what fills the rim is seen from where the glass is, not from the camera. aquarium/service/world/penguins_set.py (Glass) and
// aquarium/tools/penguins_sketch.py do the same in numbers.
// Unreal cm: x into the pool, y to the viewer's right, z up; each TV's face is x = 0.
// In: UV (the viewport's 0..1), Cam (the camera), Scene, Depth (only so the engine binds them), C (the stone's colour map),
// Geo (x the standing eye's distance from the TV, y from the eye to the bubble's mouth, z the glass's radius, w 1 / the water's index),
// Ring (x the flange's outer radius, y the lip's outer radius, z how far the eye is below the TV's middle), Base (x the mouth's distance behind the TV in the pool, y its height,
// z the water's surface, w the floor's height for the rays' lengths),
// Tv0, Tv1 (each TV: its middle's y and z, its width and height), Room (x the room's lamp, y how much of the pool's light the glass throws round it).
float4 tv = abs(Cam.y - Tv1.x) < abs(Cam.y - Tv0.x) ? Tv1 : Tv0;
float stand = Geo.x, away = Geo.y, R = Geo.z, eta = Geo.w;
float ra = Ring.x, ro = Ring.y, drop = Ring.z;
float pre = View.PreExposure;

float3 T = float3(0.0, tv.x + (UV.x - 0.5) * tv.z, tv.y + (0.5 - UV.y) * tv.w);              // this pixel on the TV's face
float3 E = float3(-stand, tv.x, tv.y - drop);                                                 // the standing eye
float3 v = normalize(T - E);
float3 M = float3(away - stand, tv.x, E.z + drop * away / stand);                            // the bubble's mouth as the picture has it: centred on the TV
float3 shift = float3(Base.x, tv.x, Base.y) - M;                                              // the picture's frame to the pool's
float3 H = E + v * ((M.x - E.x) / v.x);                                                       // where the sight line meets the wall's face
float r = length(H.yz - M.yz);
float px = max(fwidth(r), 0.05);

// the pool's light, as it comes through the glass: the engine's picture straight ahead, already exposed
float3 shine = 0.0;
shine += SceneTextureLookup(ViewportUVToSceneTextureUV(float2(0.50, 0.50), PPI_PostProcessInput0), PPI_PostProcessInput0, true).rgb;
shine += SceneTextureLookup(ViewportUVToSceneTextureUV(float2(0.35, 0.62), PPI_PostProcessInput0), PPI_PostProcessInput0, true).rgb;
shine += SceneTextureLookup(ViewportUVToSceneTextureUV(float2(0.65, 0.62), PPI_PostProcessInput0), PPI_PostProcessInput0, true).rgb;
shine = min(shine / 3.0, 4.0 * pre);

float3 outside = 0.0, inside = 0.0;
if (r > R - 3.0 * px)
{
    // the wall: sculpted rock, dark red-brown (the owner's picture), its broad lumps raked by a lamp above; the pool's light spills on it round the window
    float2 at = H.yz / 160.0;
    float3 c = C.SampleBias(CSampler, at, 1.5).rgb;                                              // softened: the map's cracks read as ink at this size
    c = lerp(c, float3(0.30, 0.25, 0.19), 0.62);
    float2 big = H.yz / 410.0 + 0.31;
    float l0 = dot(C.SampleLevel(CSampler, big, 4.0).rgb, float3(1.0, 1.0, 1.0)), lx = dot(C.SampleLevel(CSampler, big + float2(0.02, 0.0), 4.0).rgb, float3(1.0, 1.0, 1.0)),
          ly = dot(C.SampleLevel(CSampler, big + float2(0.0, 0.02), 4.0).rgb, float3(1.0, 1.0, 1.0));
    float3 n = normalize(float3(-1.0, 6.0 * (lx - l0), 6.0 * (ly - l0)));                      // faces the room (-x)
    float lamp = Room.x * (0.10 + 0.55 * saturate(dot(n, normalize(float3(-0.55, 0.0, 0.84)))));
    float spill = 0.30 * exp(-max(r - ro, 0.0) / 30.0) * saturate(0.4 + 0.6 * dot(n, normalize(float3(-1.0, 0.0, 0.0) + float3(0.0, M.y - H.y, M.z - H.z) / max(r, 1.0))));
    float3 rock = c * float3(0.55, 0.30, 0.22) * (0.70 + 0.5 * l0 / 1.2);
    float glow = dot(shine, float3(0.3, 0.5, 0.2));                                               // the pool's brightness without its colour
    outside = rock * (lamp * pre * float3(1.0, 0.9, 0.8) + Room.y * spill * lerp(float3(glow, glow, glow), shine, 0.5));
    // the ochre lip: a rounded roll of painted render (mustard in the owner's picture), lit by the lamp and, on its inner side, by the pool's brightness
    float q = saturate((r - ra) / (ro - ra));
    float3 ochre = float3(0.55, 0.31, 0.045);
    float3 lip = ochre * (Room.x * pre * (0.18 + 0.32 * sin(3.14159 * q)) + glow * Room.y * (0.10 + 0.30 * (1.0 - q)));
    outside = lerp(outside, lip, smoothstep(ro + px, ro - px, r));
    // the flange: the acrylic's own thick edge, pale aqua, carrying the pool's light, brightest toward the glass; a thin dark seal where it meets the lip
    float k = saturate((ra - r) / (ra - R));
    float3 flange = shine * Room.y * (0.55 + 0.55 * k) * float3(0.92, 1.04, 1.0) + float3(0.30, 0.62, 0.58) * lamp * pre * 0.25;
    flange *= 1.0 - 0.6 * smoothstep(1.2 + px, 0.4, ra - r);
    outside = lerp(outside, flange, smoothstep(ra + px, ra - px, r));
}
if (r < R + 3.0 * px)
{
    // through the hemisphere: the far side of the sphere about the mouth's middle, seen from its hollow side
    float3 oc = E - M;
    float b = dot(oc, v), c2 = dot(oc, oc) - R * R;
    float3 P = E + v * (-b + sqrt(max(b * b - c2, 0.0)));
    float3 n = (P - M) / R;
    float cosi = saturate(dot(v, n));
    float3 w = refract(v, -n, eta);
    float F = 0.04 + 0.96 * pow(1.0 - cosi, 5.0);
    float3 Pw = P + shift;
    // where it goes in the pool: to the surface above or the floor below (each taken as a level plane, Base.z and Base.w), at most 15 m. Seen from the camera, a
    // point there shows what lies that way: right for the floor, the surface and the far water, which fill the rim, and right for anything straight ahead (the
    // camera and the glass's middle are in line); a bird near the rim is a little out of place, never torn. (The engine picture's own depth was tried, 27 Dec:
    // it is coarser than the picture and tore near birds into blocks.)
    float tS = w.z > 1e-3 ? (Base.z - Pw.z) / w.z : 1500.0, tF = w.z < -1e-3 ? (Base.w - Pw.z) / w.z : 1500.0;
    float t = clamp(min(min(tS, tF), 1500.0), 5.0, 1500.0);
    float3 Q = Pw + w * t;
    float dq = max(Q.x - Cam.x, 1.0);
    float3 Tq = Cam + (Q - Cam) * (-Cam.x / dq);
    float2 qv = clamp(float2((Tq.y - (tv.x - 0.5 * tv.z)) / tv.z, ((tv.y + 0.5 * tv.w) - Tq.z) / tv.w), 0.001, 0.999);
    float3 seen = SceneTextureLookup(ViewportUVToSceneTextureUV(qv, PPI_PostProcessInput0), PPI_PostProcessInput0, true).rgb;
    // the acrylic: a little green where the light goes through it slant, and the room's side shines a little, most toward the rim (the flange's light in it)
    seen *= lerp(float3(1.0, 1.0, 1.0), float3(0.90, 0.98, 0.96), 1.0 - cosi);
    inside = seen * (1.0 - F) + F * shine * 0.6 * float3(0.92, 1.04, 1.0);
    inside = lerp(inside, shine * 1.25 * float3(0.9, 1.05, 1.02), 0.65 * smoothstep(R - 1.6, R - 0.6, r));     // the glass's own edge holds the pool's light
}
return lerp(outside, inside, smoothstep(R + px, R - px, r));
