// A moray in its hole: head and neck as one curve that starts at the hole's lip. The mesh is the front of the animal, 100 long and straight:
// snout x = +50, the cut end -50, y its right, z its back. The instance stands at the lip, +x the way the neck leaves it.
// The animal slides along its own curve, as an eel does: what is a behind the snout lies at Out - a, before the lip (+) or in the hole (-).
// Out: how far the snout is out, in hundredths of the mesh. Bend: (the neck's S, the head's turn to its right, the head's nod up), rad.
// Lean: how the body turns inside the hole, rad (to its right, up): the neck may swing, what is in the rock stays where it was. Gape: the lower jaw's angle, rad. Breath: the beat, -1 jaws shut, gills wide .. +1.
// Vertex colour red: how much of the jaw's turn a vertex takes (assets_moray.py works it out: the lower jaw all, the cheek behind the corner by part).
// Hinge: (behind the snout, height, the gill's opening: behind the snout, height). Skull: (its length, how long the bending neck behind it is,
// how far the gill basket swells, how far the gill's hole opens). Outputs: Spin: the turn as axis times angle; Hole: how far before the lip, cm / 0.01.
struct MORAY {
	float4 hinge, skull;
	float tip, gape, breath;                   // tip: Out
	float3 bend;
	float2 lean;

	float inside(float s) { return smoothstep(0.0, 1.0, saturate(-s / 22.0)); }
	float yaw(float s) {
		float a = tip - s;                     // behind the snout
		float neck = max(tip - skull.x, 6.0);
		float t = saturate(s / neck);
		float turn = 1.0 - smoothstep(skull.x, skull.x + skull.y, a);
		return bend.x * sin(6.2831853 * t) * t * (2.0 - t) + bend.y * turn + lean.x * inside(s);
	}
	float nod(float s) {
		return bend.z * (1.0 - smoothstep(skull.x, skull.x + skull.y, tip - s)) + lean.y * inside(s);
	}
	float3 way(float s, float yaw0, float nod0) {
		float a = yaw(s) - yaw0, b = nod(s) - nod0;
		return float3(cos(b) * cos(a), cos(b) * sin(a), sin(b));
	}
	// where the curve is at s, from the lip; the skull itself is straight
	float3 at(float s, float yaw0, float nod0) {
		float ds = s / 12.0;
		float3 c = float3(0, 0, 0);
		for (int i = 0; i < 12; ++i)
			c += way(ds * (i + 0.5), yaw0, nod0) * ds;
		return c;
	}
	float3 point_(float3 p, float jaw, out float3 spin, out float hole) {
		float behind = 50.0 - p.x;
		float3 q = p;
		// the jaw: about the corner of the mouth, down
		float w = jaw * gape, cw = cos(w), sw = sin(w), dx = hinge.x - behind, dz = p.z - hinge.y;
		q.x = 50.0 - hinge.x + dx * cw + dz * sw;
		q.z = hinge.y - dx * sw + dz * cw;
		// the gill basket fills as the mouth shuts
		float g = (behind - (hinge.z - 5.0)) / 6.0, side = p.y < 0 ? -1.0 : 1.0;
		float full = exp(-g * g) * (0.5 - 0.5 * breath);
		q.y *= 1.0 + skull.z * full;
		q.z -= skull.z * 9.0 * full * saturate(-p.z / 6.0);
		// and its opening, a small hole behind it, lets the water out
		float ox = p.x - (50.0 - hinge.z), oz = p.z - hinge.w, r2 = ox * ox + oz * oz;
		float push = skull.w * (0.5 - 0.5 * breath) * exp(-r2 / 3.0) * smoothstep(2.0, 4.0, abs(p.y));
		q.x += ox * push; q.z += oz * push;
		// along the curve
		float s = tip - behind, yaw0 = yaw(0.0), nod0 = nod(0.0);
		float3 f = way(s, yaw0, nod0), c = at(s, yaw0, nod0);
		float flat_ = max(sqrt(f.x * f.x + f.y * f.y), 1e-4);
		float3 right = float3(-f.y / flat_, f.x / flat_, 0);
		float3 up = cross(f, right);
		float ex = q.x - p.x;
		hole = s;
		// the whole turn as one axis and angle: the jaw's about y first, then the curve's
		float3 fx = f * cw + up * (-sw), uz = f * sw + up * cw;       // where the mesh's own x and z go
		float3 ax = float3(right.z - uz.y, uz.x - fx.z, fx.y - right.x);
		float sn = 0.5 * sqrt(max(dot(ax, ax), 1e-12)), cs = 0.5 * (fx.x + right.y + uz.z - 1.0);
		spin = ax * (atan2(sn, cs) * 0.5 / max(sn, 1e-6));
		return c + f * ex + right * q.y + up * q.z;
	}
};
