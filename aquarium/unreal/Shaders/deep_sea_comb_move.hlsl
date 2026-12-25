// A comb jelly (SM_DeepSea_Comb): its lobes open by the record's pamp, as aquarium/tools/deep_sea_meshes.py comb_place() opens them
// (deep_sea_move_check.py holds the two together). The mesh is one metre long in the glTF frame (x right, y back, z tailward, mouth at -z); in Unreal
// its local X = -z, Y = x, Z = y, in cm. UV1: (u turns round the shell, v from the mouth -0.5 to the top 0.5). UV2: a comb row's side (-1, 1), or a gut
// dot's corner. VC.r: the part x 32 (0 shell, 1 comb row, 2 gut dot). Lobes: pamp 0..1. Ex, Ey, Ez: the instance's axes, as long as its scale;
// Eye: the camera. Returns how far to move the vertex (cm). Nrm: its normal in the world; Part.
struct DSCOMB {
	float3 at(float u, float v, float lobes, float o) {
		float r = sqrt(saturate(1.0 - 4.0 * v * v)) * (1.0 - 0.25 * saturate(-v)) * o;
		float lobe = clamp(-v - 0.05, 0.0, 0.5) / 0.45;
		float c = cos(u), s = sin(u);
		float x = c * r * @WIDE@ * 0.5 * (1.0 + 0.55 * lobes * lobe) + c * abs(c) * lobe * 0.16 * lobes;
		float y = s * r * @THICK@ * 0.5 * (1.0 - 0.25 * lobes * lobe);
		float z = v - 0.10 * lobes * lobe * c * c;
		return float3(-z, x, y) * 100.0;                                    // in the mesh's own Unreal axes, cm
	}
};
DSCOMB k;
int part = int(VC.r * 255.0 / 32.0 + 0.5);
float scale = length(Ex);
Part = part;
if (part == 2) {                                                         // a gut dot: fixed in the body, turned to the eye
	float3 mid = WP - (Ey * UV2.x + Ez * UV2.y) * (@DOT_HALF@ * 100.0);           // its middle: the mesh has it at a corner
	float3 view = normalize(Eye - mid);
	float3 rt = normalize(cross(view, float3(0.0, 0.0, 1.0)) + float3(1e-6, 0.0, 0.0));
	float3 up = cross(rt, view);
	Nrm = view;
	return mid + (UV2.x * rt + UV2.y * up) * (@DOT_HALF@ * 100.0 * scale) * Dots - WP;
}
float u = UV1.x * 6.28318530718 + (part == 1 ? UV2.x * @ROW_HALF@ : 0.0), v = UV1.y, o = part == 1 ? @ROW_OUT@ : 1.0;
float3 q = k.at(u, v, Lobes, o);
float3 du = k.at(u + 0.01, v, Lobes, o) - k.at(u - 0.01, v, Lobes, o);
float3 dv = k.at(u, min(v + 0.01, 0.5), Lobes, o) - k.at(u, max(v - 0.01, -0.5), Lobes, o);
float3 n = cross(du, dv);
float3 out_ = float3(0.0, q.y, q.z);                                     // away from its long axis
n = dot(n, out_) < 0.0 ? -n : n;
if (dot(n, n) < 1e-12) n = float3(-sign(v + 1e-6), 0.0, 0.0);              // at a pole: along the axis
Nrm = normalize(Ex * n.x + Ey * n.y + Ez * n.z);
float3 d = q - LP;
return Ex * d.x + Ey * d.y + Ez * d.z;
