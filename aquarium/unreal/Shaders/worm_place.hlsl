// From the mesh and the instance to worm_move, and back to the world. UV0: t, u; UV1: part, spare; VC: the dice (which crown, two chances).
// Phase: how far it has gone in (half a turn = all). Ex Ey Ez: the instance's axes in the world, as long as its scale.
WORM a;
a.hid = saturate(Phase * 2.0); a.seed = Seed; a.form = Form;
float scale2 = max(dot(Ez, Ez), 1e-6);
float3 flow = float3(S0.xy, 0);
a.dir = float2(dot(flow, Ex), dot(flow, Ey)) / sqrt(scale2);
a.amp = saturate(S0.z / 27.0);
a.angle = PhaseNow - S0.w * dot(WP.xy, S0.xy) + 3.14159265;     // as the anemones: the water's speed goes as its sine
float3 n1;
float3 at = a.point_(UV1.x, UV0.x, UV0.y, VC.rgb, n1);
Nrm = normalize(Ex * n1.x + Ey * n1.y + Ez * n1.z);
Tell = a.skin(UV1.x, UV0.x, UV0.y, VC.rgb);
float3 off = at - LP;
return Ex * off.x + Ey * off.y + Ez * off.z;
