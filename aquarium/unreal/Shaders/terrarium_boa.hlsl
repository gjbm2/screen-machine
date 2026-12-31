// The terrarium's emerald tree boa, one vertex: aquarium/tools/terrarium_boa.py's pose() line for line (and backs()), so that the engine lays the skin
// along the line the world sends. aquarium/tools/terrarium_move_check.py runs this text beside pose() on every vertex, in millimetres.
// Points: the plug-in's points (SHAPE row 0, the world's terrarium.py shapes()): @N@ points from the tail to the snout, Unreal's world in cm, w = the
// half width there (cm); Old: 0, or 80 in the pass that asks where it was. WP, LP: the vertex where nothing moves it, in the world and in the mesh.
// UV1: body (share of the length from the tail, angle round it: 0 the belly, pi the back); head and eyes (right, up in head lengths). UV2: (tail-ward, part:
// 0 body, 1 head, 2 eyes). Nl: the mesh's normal, world. Ex Ey Ez: the instance's axes (the record's: the head's), as long as its scale: nose, right, up.
// Returns the offset in the world, cm. Nrm: the posed normal, world.
struct BOA {
	int row;
	float3 unit(float3 v) { return v / max(length(v), 1e-9); }
	float ramp(float a, float b, float x) { float t = saturate((x - a) / (b - a)); return t * t * (3.0 - 2.0 * t); }
	float4 at(Texture2D T, int i) { int k = i < 0 ? 0 : (i > @N@ - 1 ? @N@ - 1 : i); return T.Load(int3(k, row, 0)); }
	float3 cr(float3 a, float3 b) { return -cross(a, b); }               // the scene's cross product, in Unreal's (mirrored) axes
	// np.gradient along the line
	float3 grad(Texture2D T, int i) {
		if (i <= 0) return at(T, 1).xyz - at(T, 0).xyz;
		if (i >= @N@ - 1) return at(T, @N@ - 1).xyz - at(T, @N@ - 2).xyz;
		return (at(T, i + 1).xyz - at(T, i - 1).xyz) * 0.5;
	}
	// backs() before its smoothing: away from the inside of the bend, a little toward up
	float3 bent(Texture2D T, int i) {
		int k = i < 0 ? 0 : (i > @N@ - 1 ? @N@ - 1 : i);
		float3 a = at(T, k + 3).xyz, m = at(T, k).xyz, b = at(T, k - 3).xyz;
		return -(a - 2.0 * m + b) / max(length(a - b), 1e-4) + float3(0.0, 0.0, 0.30);
	}
	// backs() at point i: smoothed (a gaussian of 1.6 points, out to 6, the ends held), square to the line
	float3 back(Texture2D T, int i) {
		float3 s = float3(0.0, 0.0, 0.0);
		float wsum = 0.0;
		for (int k = -6; k <= 6; k++) {
			float w = exp(-0.5 * k * k / (1.6 * 1.6));
			s += w * bent(T, i + k);
			wsum += w;
		}
		s /= wsum;
		float3 t = unit(grad(T, i));
		return unit(s - dot(s, t) * t);
	}
};

BOA B;
B.row = int(Old + 0.5);
float L = length(Ex);
float3 nose = Ex / L, right = Ey / L, top = Ez / L, tail = -nose;
float3 home = WP - (Ex * LP.x + Ey * LP.y + Ez * LP.z);                 // the instance's place: the record's, the head's
float3 P, n;
int part = int(UV2.y + 0.5);
// the mesh's own normal back in its own frame (the left enclosure's: x right, y up, z to the glass), for the head's as it was made
float3 ng = float3(dot(Nl, right), dot(Nl, top), -dot(Nl, nose));
if (part > 0) {
	float3 p = float3(UV1.x, UV1.y, UV2.x) * @HEAD@;
	P = home + right * p.x + top * p.y + tail * p.z;
	float3 h = float3(dot(ng, float3(@SR0@)), dot(ng, float3(@SR1@)), dot(ng, float3(@SR2@)));    // the normal in the head's frame as made
	n = right * h.x + top * h.y + tail * h.z;
} else {
	// the line's length, and the place along it of this point
	float total = 0.0;
	for (int i1 = 0; i1 < @N@ - 1; i1++) total += length(B.at(Points, i1 + 1).xyz - B.at(Points, i1).xyz);
	float stop = total - @NAPE@ * @HEAD@;
	float q = saturate(UV1.x) * stop;
	float run = 0.0, f = 0.0;
	int seg = @N@ - 2;
	for (int i2 = 0; i2 < @N@ - 1; i2++) {
		float l = length(B.at(Points, i2 + 1).xyz - B.at(Points, i2).xyz);
		if (run + l >= q) { seg = i2; f = l > 0.0 ? (q - run) / l : 0.0; break; }
		run += l;
	}
	f = saturate(f);
	// where `stop` is on the line
	float runs = 0.0, fs = 1.0;
	int segs = @N@ - 2;
	for (int i3 = 0; i3 < @N@ - 1; i3++) {
		float l3 = length(B.at(Points, i3 + 1).xyz - B.at(Points, i3).xyz);
		if (runs + l3 >= stop) { segs = i3; fs = l3 > 0.0 ? (stop - runs) / l3 : 0.0; break; }
		runs += l3;
	}
	fs = saturate(fs);
	float4 a0 = B.at(Points, seg), a1 = B.at(Points, seg + 1);
	float3 c = lerp(a0.xyz, a1.xyz, f);
	float3 tt = B.unit(lerp(B.unit(B.grad(Points, seg)), B.unit(B.grad(Points, seg + 1)), f));
	// the back: near the head it is the head's
	float l0 = run, l1 = run + length(a1.xyz - a0.xyz);
	float3 u0 = B.back(Points, seg), u1 = B.back(Points, seg + 1);
	float w0 = B.ramp(total - 20.0, total - 6.0, l0), w1 = B.ramp(total - 20.0, total - 6.0, l1);
	u0 = B.unit(u0 * (1.0 - w0) + top * w0);
	u1 = B.unit(u1 * (1.0 - w1) + top * w1);
	float3 nn = lerp(u0, u1, f);
	float e = B.ramp(stop - 5.0, stop, q);
	tt = B.unit(tt * (1.0 - e) - tail * e);                              // the last ring lies square on the head's own
	nn = B.unit(nn - dot(nn, tt) * tt);
	float3 b = B.cr(tt, nn);
	float r = lerp(a0.w, a1.w, f);
	float rx = r * (1.0 - e) + @NAPE_W@ * e, ry = r * (1.0 - e) + @NAPE_H@ * e;
	float3 end = home + top * @NAPE_MID@ + tail * @NAPE@ * @HEAD@;
	float3 cs = lerp(B.at(Points, segs).xyz, B.at(Points, segs + 1).xyz, fs);
	c = c + (end - cs) * e;
	float a = UV1.y;
	float cp = saturate(cos(a));
	float flat = 1.0 - 0.16 * cp * cp;
	float ridge = 1.0 + 0.05 * exp(-((a - 3.14159265) / 0.35) * ((a - 3.14159265) / 0.35));
	P = c + b * (rx * sin(a)) - nn * (ry * cos(a) * flat * ridge);
	n = b * (sin(a) / max(rx, 1e-3)) - nn * (cos(a) / max(ry * flat * ridge, 1e-3));
}
Nrm = normalize(n + float3(0.0, 0.0, 1e-6));
return P - WP;
