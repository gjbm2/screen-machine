// Every point the penguins' level draws, moved to where the TV's curved acrylic panel shows it to somebody standing in front of that TV
// (aquarium/handover/penguins.md, "The window, 28 Dec"). The camera is that viewer's own, its picture the TV's pane, so the engine draws the bent
// view at the picture's own pixels: nothing is enlarged after it is drawn. The same sums as aquarium/tools/penguins_lens.py.
// The panel: its mouth the TV's face; z = -D (1 - r^P) inside it, r = ((|x|/A)^Q + (|y|/B)^Q)^(1/Q) from the TV's middle; 0 beyond (the frame).
// A point is seen along the way light takes from it to the eye, the shortest in time (Fermat). Where that way crosses the glass is read from a table
// of the converged solve (Lens: penguins_lens.py; by the slopes of the point's straight line from the eye and its depth), then made exact by
// PL_STEPS of Newton's steps (1 in the picture's passes; none in shadows and for the bubbles and specks, where a pixel or two is not seen). The point is drawn that far from the eye (air and water together: the haze is the water's) along the line through that place.
// 28 Dec: the whole solve in every vertex pass (85 sums of the glass's shape a point) took the P4000 from 14 to 27 ms; this is about 4.
// In: P (the point in Unreal's world, cm, before any offset), Moved (the material's own offset: the answer has it in), Cam, Fwd (the view's place
// and way: which TV's viewer this is: the eye nearest the view's line, the camera itself in the picture's passes; a shadow's view is centred on it),
// Lens (the table). Out: the world position offset, cm.
struct PenguinLens
{
    float3 E;
    float2 M;

    float4 glass(float2 q)              // q: room metres on the TV's face. (z, dz/dx, dz/dy, r)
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

    float2 inside(float2 q)             // kept on the glass: a place beyond its edge comes back along its line from the middle
    {
        return M + (q - M) * min(1.0, 0.999 / max(glass(q).w, 1e-6));
    }

    float3 unit(float3 v)
    {
        return v / max(length(v), 1e-5);
    }

    float2 grad(float2 q, float3 p)
    {
        float4 s = glass(q);
        float3 g = float3(q, s.x);
        float3 u = unit(g - E) + 1.333 * unit(g - p);
        return float2(u.x + u.z * s.y, u.y + u.z * s.z);
    }
};

float3 Q = P + Moved;
float3 p = float3(Q.y, Q.z, -Q.x) * 0.01;                     // room metres: x right, y up, z toward the viewer
float3 c = float3(Cam.y, Cam.z, -Cam.x) * 0.01;
float3 f = normalize(float3(Fwd.y, Fwd.z, -Fwd.x));
float3 EA = float3(@PL_EA@), EB = float3(@PL_EB@);
float3 ca = EA - c, cb = EB - c;
PenguinLens L;
L.E = length(ca - dot(ca, f) * f) <= length(cb - dot(cb, f) * f) ? EA : EB;
L.M = float2(L.E.x, @PL_MY@);
if (p.z > -1e-3)
    return Moved;                                              // the room's side of the TV: no part of the pool

float3 rel = p - L.E;
float h = L.E.z - p.z;
float2 uv = saturate(float2(atan2(rel.x, h), atan2(rel.y, h)) / @PL_TMAX@ * 0.5 + 0.5) * float2(@PL_NX@ - 1, @PL_NY@ - 1);
float w = sqrt(saturate(-p.z / @PL_SMAX@)) * (@PL_NZ@ - 1);
int2 i0 = min(int2(uv), int2(@PL_NX@ - 2, @PL_NY@ - 2));
float2 fr = uv - float2(i0);
int k0 = min(int(w), @PL_NZ@ - 2);
float fz = w - k0;
float2 xy = L.M;
for (int sl = 0; sl < 2; sl++)
{
    int k = k0 + sl;
    int2 o = int2((k % @PL_TX@) * @PL_NX@, (k / @PL_TX@) * @PL_NY@) + i0;
    float2 t00 = Lens.Load(int3(o, 0)).xy, t10 = Lens.Load(int3(o + int2(1, 0), 0)).xy;
    float2 t01 = Lens.Load(int3(o + int2(0, 1), 0)).xy, t11 = Lens.Load(int3(o + int2(1, 1), 0)).xy;
    xy += lerp(lerp(t00, t10, fr.x), lerp(t01, t11, fr.x), fr.y) * (sl == 0 ? 1.0 - fz : fz);
}
for (int n = 0; n < @PL_STEPS@; n++)
{
    float2 g0 = L.grad(xy, p);
    float2 hx = (L.grad(xy + float2(1e-3, 0.0), p) - g0) / 1e-3;
    float2 hy = (L.grad(xy + float2(0.0, 1e-3), p) - g0) / 1e-3;
    float a = hx.x, b = 0.5 * (hx.y + hy.x), cc = hy.y;
    float det = a * cc - b * b;
    float2 st = (a > 0.0 && det > 1e-9) ? -float2(cc * g0.x - b * g0.y, a * g0.y - b * g0.x) / det : float2(0.0, 0.0);
    st *= min(1.0, 0.02 / max(length(st), 1e-9));
    xy = L.inside(xy + st);
}
float3 G = float3(xy, L.glass(xy).x);
float3 V = L.E + L.unit(G - L.E) * (length(G - L.E) + length(p - G));
return float3(-V.z, V.x, V.y) * 100.0 - P;
