// home-reef: the cleaner shrimp (SM_HomeReef_Shrimp), every vertex where aquarium/tools/home_reef_shrimp.py Shrimp.posed() puts it, from the record alone
// (home_reef.RECORDS, "shrimp"). home_reef_move_check.py lays this text beside the Python, vertex by vertex, in mm.
// Worked in the body's frame, body lengths (x its right, y up, z toward its tail); the mesh is that in glTF metres, so its local X = -z, Y = x, Z = y, cm.
// Inputs:
//   LP       the vertex where nothing moves it (the mesh's own, Unreal's local axes)
//   UV1      (along, part): how far along its limb, 0 the hip .. 1 the tip; the part (home_reef_shrimp.PARTS: 2 walking leg, 3 long feeler,
//            4 short feeler, 6 swimming leg)
//   UV2      (side, limb): -1 its left, 1 its right, 0 the middle; which limb of its kind, front to back
//   Phase Amp Pect K   the record: the legs' gait (turns) and how fast it walks (0..1); the rocking's rhythm (turns), which the swimming legs beat to;
//            K = (the rocking now, the left feeler, the right feeler), -1..1
//   Ex Ey Ez the instance's axes in the world, as long as its scale (its length)
// Returns how far to move the vertex (cm, the world).
struct HRSHRIMP {
	float3 feeler(float3 p, float s, float a, float much, float f, bool longer) {
		float3 root = float3(s * 0.026, 0.066, -0.35);
		float ang = -s * much * f * (0.45 + 0.55 * a) + (longer ? 0.0 : -s * 0.15 * f);
		float nod = 0.22 * f * a * (longer ? 1.0 : -1.0);
		float3 q = p - root;
		float c = cos(ang), si = sin(ang);
		float x = q.x * c + q.z * si, zz = q.z * c - q.x * si;
		float y = q.y * cos(nod) + zz * sin(nod);
		return root + float3(x, y, zz);
	}
};
HRSHRIMP s;
float3 P = float3(LP.y, LP.z, -LP.x) * 0.01;
float a = max(UV1.x, 0.0), side = UV2.x, limb = UV2.y;      // never below 0: in the engine a hip's 0 comes back a hair under it (the UVs are packed), and pow() of that is NaN: 25 Dec, the legs drawn as rods
int part = int(UV1.y + 0.5);
if (part == 2) {                                                        // a walking leg: back while it stands and pushes, forward through the water
	float turn = 6.28318530718 * (Phase + limb / 3.0 + (side > 0.0 ? 0.5 : 0.0));
	float w = saturate((a - 0.10) / 0.90);
	P.z += 0.075 * Amp * cos(turn) * w;
	P.y += 0.045 * Amp * max(-sin(turn), 0.0) * w * w;
	float r = -K.x * @ROCK_MOST@;                                       // the feet stay where they stand while the body rocks
	float wr = pow(a, 1.5);
	float3 back = float3(P.x * cos(r) - P.y * sin(r), P.y * cos(r) + P.x * sin(r), P.z);
	P = P + (back - P) * wr;
} else if (part == 3 || part == 4) {                                    // the feelers: swept back beside the body (-1) .. forward and out toward what is there (1)
	float f = side < 0.0 ? K.y : K.z;
	P = s.feeler(P, side < 0.0 ? -1.0 : 1.0, a, part == 3 ? 0.75 : 0.50, f, part == 3);
} else if (part == 6) {                                                 // the swimming legs' own slow beat
	P.z += 0.018 * sin(6.28318530718 * (Pect - limb / 5.0)) * pow(a, 1.3);
}
float3 Lnew = float3(-P.z, P.x, P.y) * 100.0, dl = Lnew - LP;
return Ex * dl.x + Ey * dl.y + Ez * dl.z;
