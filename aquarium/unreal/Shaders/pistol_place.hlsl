// From the mesh and the instance to pistol_move, and back to the world. Ex Ey Ez: the instance's axes in the world, as long as its scale.
PISTOL a;
a.phase = Phase; a.amp = Amp; a.beat = Pect; a.push = Pamp; a.pitch = Bend; a.seed = Seed; a.k = K;
float3 spin;
float3 off = a.place(LP, VC.r, VC.g, VC.b, spin) - LP;
Spin = (Ex * spin.x + Ey * spin.y + Ez * spin.z) / sqrt(max(dot(Ez, Ez), 1e-9));
return Ex * off.x + Ey * off.y + Ez * off.z;
