// A string of the deep sea (SM_DeepSea_Nanomia, SM_DeepSea_Rope): every vertex placed from its row of the points texture, as
// aquarium/tools/deep_sea_meshes.py strand_place() places it (deep_sea_move_check.py holds the two together). Points: centimetres in Unreal's axes from
// the string's head (the instance's place), w = 0..100 (a bell's squirt, else how far its threads are out); rows 0-79 now, 80-159 the frame before (Old).
// The row: @ROWFIX@ for the small ones (40 points each, one after another, the instance's Variant says which), or the Variant itself for a rope.
// UV0..UV3: the mesh's numbers (deep_sea_meshes.py, top). VC.a: a thread's side of its ribbon. Ex, Ey, Ez: the instance's axes, as long as its scale.
// WP, LP: the vertex where nothing moves it, in the world and in the mesh. Returns how far to move it (cm). Nrm: its normal; Part: which part.
struct DSSTRAND {
	int row, first;
	float4 at(Texture2D T, int i) { int k = i < 0 ? 0 : (i > @NPTS@ - 1 ? @NPTS@ - 1 : i); return T.Load(int3(first + k, row, 0)); }
	float3 cr(float3 a, float3 b) { return -cross(a, b); }           // the scene's cross product, written in Unreal's (mirrored) axes
	float3 scene(float3 v) { return float3(-v.z, v.x, v.y); }          // a direction of the scene's axes in Unreal's
};
DSSTRAND d;
int which = int(Row + 0.5);
d.row = (@ROWFIX@ >= 0 ? @ROWFIX@ : which) + int(Old + 0.5);
d.first = @ROWFIX@ >= 0 ? @STRIDE@ * which : 0;
int part = int(UV1.y + 0.5);
float scale = length(Ey), cm = 100.0 * scale;
float3 home = WP - (Ex * LP.x + Ey * LP.y + Ez * LP.z);
float t = UV1.x;
int i = int(floor(t));
i = i > @NPTS@ - 2 ? @NPTS@ - 2 : i;
float f = t - i;
float4 p0 = d.at(Points, i), p1 = d.at(Points, i + 1);
float3 root = p0.xyz + (p1.xyz - p0.xyz) * f;
float wi = p0.w;
float3 tg = i == 0 ? p1.xyz - p0.xyz : p1.xyz - d.at(Points, i - 1).xyz;
tg = normalize(tg + float3(0.0, 0.0, 1e-7));
float3 own = normalize(Ey);
float3 ref = @REF_OWN@ > 0.5 ? own : (abs(tg.z) > 0.98 ? own : float3(0.0, 0.0, 1.0));
float3 A = normalize(ref - tg * dot(ref, tg) + float3(1e-7, 0.0, 0.0));
float3 B = d.cr(tg, A);
float3 o = root;
Nrm = A;
if (part == 0) {                                                       // the stem
	float3 r = cos(UV2.x) * A + sin(UV2.x) * B;
	o = root + cm * UV2.y * r;
	Nrm = r;
} else if (part == 1) {                                                // a bell: off the stem to its side, mouth back and out; squeezed as it squirts
	float sg = UV3.y < 0.0 ? -1.0 : 1.0, grow = abs(UV3.y);
	float3 side = A * sg;
	float3 up = normalize(-tg * 0.6 + side * 0.8);
	float3 x = d.cr(up, B);
	float sq = 1.0 - 0.10 * wi / 100.0;
	float3 mid = root + cm * grow * side * (@BELL0@ * 0.75);
	o = mid + cm * grow * (UV2.x * @BELL0@ * sq * x + UV2.y * @BELL1@ * sq * B + UV3.x * @BELL2@ * up);
	Nrm = normalize(o - mid + float3(0.0, 0.0, 1e-7));
} else if (part == 2) {                                                // a leaf
	float3 away = cos(UV2.x) * A + sin(UV2.x) * B;
	float3 ov = away * 0.85 + tg * UV2.y;
	float3 across = d.cr(tg, away);
	float lng = UV3.x * (0.6 + 0.4 * wi / 100.0) * cm;
	o = root + ov * (lng * UV3.y) + across * (lng * UV0.x);
	Nrm = normalize(d.cr(ov, across));
} else {                                                               // a thread: out to one side, then hanging, a slow wave in it; a ribbon turned to the eye
	float s = max(UV2.x, 0.0);
	float lng = UV0.y * (1.0 - @SPREAD@ + @SPREAD@ * (0.15 + 0.85 * wi / 100.0)) * cm;
	float3 side = d.scene(float3(UV3.x, UV3.y, UV0.x));
	float wv = UV2.y + 5.0 * s, s2 = s + 0.04, wv2 = wv + 0.2;
	float3 a = root + lng * ((0.55 * (1.0 - exp(-3.0 * s))) * side + float3(-0.05 * cos(wv), 0.05 * sin(wv), -pow(s, 1.3) * 0.9));
	float3 b = root + lng * ((0.55 * (1.0 - exp(-3.0 * s2))) * side + float3(-0.05 * cos(wv2), 0.05 * sin(wv2), -pow(s2, 1.3) * 0.9));
	float3 toward = Eye - home - a;
	float3 across = normalize(d.cr(b - a, toward) + float3(0.0, 0.0, 1e-7));
	o = a + across * (@THREAD_HALF@ * cm * (2.0 * VC.a - 1.0) * Ribbon);
	Nrm = normalize(toward);
}
Part = part;
return home + o - WP;
