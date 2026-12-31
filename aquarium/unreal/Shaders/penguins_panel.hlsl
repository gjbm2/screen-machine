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
        if (@PL_FORM@ == 1)                                      // the pillow (penguins_set.panel): -D (1 - |x/a|^p)(1 - |y/b|^p), r = max(|x/a|, |y/b|)
        {
            float rr = max(u.x, u.y);
            if (rr >= 1.0)
                return float4(-@PL_RIM@, 0.0, 0.0, rr);
            float2 g = 1.0 - pow(u, @PL_P@);
            float2 dg = @PL_D@ * @PL_P@ * pow(u, @PL_P@ - 1.0) / float2(@PL_A@, @PL_B@);
            return float4(-@PL_D@ * g.x * g.y - @PL_RIM@, dg.x * g.y * sign(rel.x), dg.y * g.x * sign(rel.y), rr);
        }
        float m = max(u.x, u.y);                                 // r taken over its larger part: u^Q alone underflows near the middle
        float r = m * pow(pow(u.x / m, @PL_Q@) + pow(u.y / m, @PL_Q@), 1.0 / @PL_Q@);
        if (r >= 1.0)
            return float4(-@PL_RIM@, 0.0, 0.0, r);
        float k = @PL_P@ * @PL_D@ * pow(r, @PL_P@ - 1.0);       // dz/dr; dr/du = (u/r)^(Q-1), never over 1 (r^(P-Q) alone overflows: a NaN, 28 Dec)
        float2 dr = pow(u / r, @PL_Q@ - 1.0) / float2(@PL_A@, @PL_B@);
        return float4(-@PL_D@ * (1.0 - pow(r, @PL_P@)) - @PL_RIM@, k * dr.x * sign(rel.x), k * dr.y * sign(rel.y), r);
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
glow = isfinite(glow) ? max(glow, 0.0) : 0.0;                                       // the picture's last row can hold no light, or none that is real
// Never black (owner 27 Dec: the glass "goes to the edge of the window"): outside the panel's rounded corners, the wall it is set in, and round its edge
// the silicone joint, both lit as the room's wall is, with a little of the pool's light on them from the glass beside.
float3 wall = float3(0.060, 0.058, 0.054) * pre + 0.10 * glow * float3(0.75, 1.0, 0.90);
if (s.w >= 1.0)
    return wall;                                                                     // the frame's corners: a few cm of the wall
if (edge < @PL_SEAL@)
    return lerp(float3(0.030, 0.031, 0.032) * pre + 0.12 * glow * float3(0.75, 1.0, 0.90), wall, 0.3);    // the joint: grey silicone, a few pixels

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
// The viewing room behind the viewer, in the acrylic: what tells the eye the glass's shape (owner, 28 Dec: "some subtle reflections as a tell"), as a
// curved window or tunnel shows it: the room's lamps as soft streaks that bend along the curve, the edges brighter where the glass is seen slantwise
// (fres), the dim room and the viewer's own shape in it. Each is traced: the light coming back from this place on the glass goes along refl.
float3 G = float3(q + t * d.xy, at.x);                                               // this place on the glass, room metres
float3 warm = float3(1.0, 0.95, 0.86);
float3 room = (0.006 + 0.10 * Fade * glow / max(pre, 1e-6)) * warm * pre;          // the dim wall, lit a little by the pool's own light
// the viewer: a soft dark shape where the light coming back would have met them (shoulders 0.48 m across, a head over them)
float tp = (E.z - G.z) / max(refl.z, 1e-3);
float3 B = G + tp * refl;
float halfw = B.y > E.y - 0.18 ? 0.10 : 0.24;
float body = (1.0 - smoothstep(halfw - 0.04, halfw + 0.04, abs(B.x - E.x))) * (1.0 - smoothstep(E.y + 0.08, E.y + 0.16, B.y));
room *= 1.0 - 0.6 * body;
// the lamps: two long diffuse panels across the ceiling (1.3 m over the TV's middle, 0.9 and 2.4 m out into the room, about 40 cm wide and soft, ending
// 3 m either side): broad soft sheens that bend with the glass, not lines (thin strips read as scratches, 28 Dec)
float lamps = 0.0;
if (refl.y > 0.02)
{
    float3 H = G + (1.3 - G.y) / refl.y * refl;
    float along = 1.0 - smoothstep(2.5, 3.0, abs(H.x - E.x));
    lamps = (exp(-pow((H.z - 0.9) / 0.20, 2.0)) + exp(-pow((H.z - 2.4) / 0.20, 2.0))) * along;
}
room += @PL_LAMP@ * lamps * warm * pre;
float through = @PL_THICK@ / max(sqrt(1.0 - (1.0 - ci * ci) / (1.49 * 1.49)), 0.2);          // metres of acrylic on the way
float3 tint = exp(-through * float3(0.9, 0.35, 0.55));
float3 col = seen * tint * (1.0 - fres) + room * fres;
// the lit edge of the sheet just inside the joint: a hair of the pool's light, pale green
col += 0.20 * glow * float3(0.75, 1.0, 0.90) * exp(-(edge - @PL_SEAL@) / 0.0025);
return col;
