// The panel itself, over the finished picture before the bloom (aquarium/handover/penguins.md, "The window, 28 Dec"): every pixel is read at its own
// place (the bend is in the geometry: penguins_lens.hlsl), and only the glass's own light is added: the room's reflection in the acrylic, most where it
// turns away steeply toward the frame; a faint green where the light crosses more acrylic; the dark silicone joint round the TV's edge and the frame's
// corners beyond the panel's rounded ones; and the acrylic's lit edge just inside the joint, as a cut sheet's edge carries the light along it.
// The panel's numbers are penguins_lens.hlsl's. In: UV (the viewport's 0..1), Scene (the picture at this pixel), Cam, Fwd (the view: which TV), Fade (0..1, the scene's light on the room's
// side, from the pool's own: the room is lit by what comes through). Out: the colour, pre-exposed as the picture is.
struct PenguinPanel
{
    float2 M;

    float4 glass(float2 q)
    {
        float2 rel = q - M;
        float2 u = max(abs(rel) / float2(@PL_A@, @PL_B@), 1e-6);
        float r = pow(pow(u.x, @PL_Q@) + pow(u.y, @PL_Q@), 1.0 / @PL_Q@);
        if (r >= 1.0)
            return float4(-@PL_RIM@, 0.0, 0.0, r);
        float k = @PL_P@ * pow(max(r, 1e-4), @PL_P@ - @PL_Q@) * @PL_D@;
        return float4(-@PL_D@ * (1.0 - pow(r, @PL_P@)) - @PL_RIM@, k * pow(u.x, @PL_Q@ - 1.0) / @PL_A@ * sign(rel.x), k * pow(u.y, @PL_Q@ - 1.0) / @PL_B@ * sign(rel.y), r);
    }
};

float3 c = float3(Cam.y, Cam.z, -Cam.x) * 0.01;
float3 f = normalize(float3(Fwd.y, Fwd.z, -Fwd.x));
float3 EA = float3(@PL_EA@), EB = float3(@PL_EB@);
float3 ca = EA - c, cb = EB - c;
float3 E = length(ca - dot(ca, f) * f) <= length(cb - dot(cb, f) * f) ? EA : EB;
PenguinPanel L;
L.M = float2(E.x, @PL_MY@);
float2 q = L.M + float2((UV.x - 0.5) * 2.0 * @PL_A@, (0.5 - UV.y) * 2.0 * @PL_B@);         // the place on the TV's face: the camera's picture is the pane
float3 seen = Scene.rgb;
float pre = View.PreExposure;
float edge = min(@PL_A@ - abs(q.x - L.M.x), @PL_B@ - abs(q.y - L.M.y));
float4 s = L.glass(q);
float glow = dot(seen, float3(0.2126, 0.7152, 0.0722));
if (s.w >= 1.0)
    return float3(0.010, 0.011, 0.012) * pre;                                       // the frame's corners: the wall the panel is set in, in the room's light
if (edge < @PL_SEAL@)
    return float3(0.003, 0.0035, 0.004) * pre + 0.04 * glow * saturate(1.0 - (@PL_SEAL@ - edge) / 0.004);    // the joint, a little of the glass's light at its inner side

// where the viewer's sight meets the glass
float3 d = normalize(float3(q, 0.0) - E);
float t = 0.0;
for (int i = 0; i < 4; i++)                                                        // 4: the normal for the light the glass gives back; 8 cost the P4000 0.25 ms more
{
    float3 h = float3(q, 0.0) + t * d;
    float4 g = L.glass(h.xy);
    float slope = d.z - (g.y * d.x + g.z * d.y);
    t = max(t - (h.z - g.x) / min(slope, -1e-3), 0.0);
}
float4 at = L.glass(q + t * d.xy);
float3 n = normalize(float3(at.y, at.z, -1.0));                                       // into the water
float ci = saturate(dot(d, n));
float r0 = 0.039;                                                                    // acrylic, 1.49, in air
float fres = r0 + (1.0 - r0) * pow(1.0 - ci, 5.0);
float3 refl = reflect(d, -n);
// the room behind the viewer, in the acrylic: dim, lighter overhead (its lamps), lit a little by the pool's own light
float3 room = (0.006 + 0.030 * saturate(refl.y) * saturate(refl.y) + 0.10 * Fade * glow / max(pre, 1e-6)) * float3(1.0, 0.96, 0.90) * pre;
float through = @PL_THICK@ / max(sqrt(1.0 - (1.0 - ci * ci) / (1.49 * 1.49)), 0.2);          // metres of acrylic on the way
float3 tint = exp(-through * float3(0.9, 0.35, 0.55));
float3 col = seen * tint * (1.0 - fres) + room * fres;
// the lit edge of the sheet just inside the joint: a hair of the pool's light, pale green
col += 0.20 * glow * float3(0.75, 1.0, 0.90) * exp(-(edge - @PL_SEAL@) / 0.0025);
return col;
