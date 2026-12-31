// The pistol shrimp's limbs, as an offset in its own axes (cm; the body is 100 long: rostrum x = +50, tail fan -50, y its right, z its back;
// it walks on z = -16.5). Mesh and part numbers: aquarium/tools/assets_watchman.py. aquarium/tools/watchman_pose.py compiles this same text.
// Phase: the gait, turns; the world moves it with the way walked, so a foot on the sand stays where it is. Amp: how far it steps, 0 standing.
// Beat: the swimming legs' beat, turns. Push 0..1: 1 = both hands down and together before it, as a shovel; 0 = lifted and apart.
// K: where its left and its right feeler point (turns of a half circle from straight ahead, + to its right), and how far the tail is curled under.
// Pitch: how steeply the feelers rise (x 90 degrees). Every input that moves comes through a PreviousFrameSwitch.
struct PISTOL {
	float phase, amp, beat, push, pitch, seed;
	float3 k;

	float3 turned(float3 v, float3 axis, float a) {
		float s = sin(a), c = cos(a);
		return v * c + cross(axis, v) * s + axis * (dot(axis, v) * (1.0 - c));
	}
	float ease(float x) { return x * x * (3.0 - 2.0 * x); }

	// The tail: straight in the mesh, bent under in one even curve from the carapace's edge back. It hangs a little even at rest.
	float3 tail(float3 p, out float bent) {
		bent = 0.0;
		if (p.x > 11.0) return p;
		float a = -(0.30 + 1.9 * k.z), s = (11.0 - p.x) / 61.0, t = a * s;
		if (abs(a) < 0.02) return p;
		bent = t;
		float r = 61.0 / a;
		return float3(11.0 - r * sin(t) + p.z * sin(t), p.y, r * (1.0 - cos(t)) + p.z * cos(t));
	}
	// One foot's way: on the sand for 0.68 of a step, carried back as the body goes on; then lifted and swung forward.
	void step_(float ph, out float fore, out float lift) {
		if (ph < 0.68) {
			fore = 0.5 - ph / 0.68;
			lift = 0.0;
		} else {
			float u = (ph - 0.68) / 0.32;
			fore = ease(u) - 0.5;
			lift = sin(3.14159265 * u);
		}
	}
	// A feeler's direction t of the way out: it leaves the head forward and up, and bends round to where it points.
	float3 whip(float yaw, float t) {
		float a = yaw * lerp(0.35, 1.0, ease(saturate(t / 0.30))), b = 1.5707963 * pitch + 0.55 * (1.0 - t) * (1.0 - t) - 0.10 * t;
		return float3(cos(b) * cos(a), cos(b) * sin(a), sin(b));
	}

	float3 place(float3 lp, float code, float along, float own, out float3 spin) {
		float3 p = lp;
		float side = lp.y < 0.0 ? -1.0 : 1.0, bent = 0.0;
		spin = float3(0, 0, 0);
		int part = (int)floor(code * 16.0 + 0.5);
		float bob = amp * 0.7 * sin(12.5663706 * phase);
		if (part == 0) {
			p = tail(p, bent);
			spin = float3(0, bent, 0);
			p.z += bob;
		} else if (part == 1) {
			// swimming legs: a wave from the last pair to the first
			float a = 0.62 * sin(6.2831853 * (beat + own)) - 0.10;
			p.x += along * 8.0 * a;
			p.z += along * along * 2.4 * abs(a);
			p = tail(p, bent);
			spin = float3(0, bent + 0.5 * a, 0);
			p.z += bob;
		} else if (part == 2 || part == 3) {
			float big = part == 2 ? 1.0 : -1.0;
			float3 root = part == 2 ? float3(36.0, 6.0, -3.5) : float3(36.0, -6.0, -4.5);
			float up = 1.0 - push, shove = push * amp * 0.05 * sin(6.2831853 * phase + big);
			float a = -along * (0.20 * up + 0.03 * sin(6.2831853 * (seed + 2.0 * beat * 0.0)) * up) , b = along * big * (0.22 * up + shove);
			float3 q = p - root;
			q = turned(q, float3(0, 1, 0), a);
			q = turned(q, float3(0, 0, 1), b);
			p = root + q;
			p.z += bob;
			spin = float3(0, a, b);
		} else if (part == 4) {
			float yaw = 3.14159265 * (side < 0.0 ? k.x : k.y);
			float3 root = float3(44.5, 3.4 * side, 0), at = root;
			float len = max(lp.x - 44.5, 0.0), t = len / 145.0;
			float3 d;
			for (int i = 0; i < 6; ++i) {
				at += whip(yaw, t * (i + 0.5) / 6.0) * (len / 6.0);
			}
			d = whip(yaw, t);
			float3 right = normalize(float3(-d.y, d.x, 0.0001)), top = cross(d, right);
			p = at + right * (lp.y - root.y) + top * lp.z;
			p.z += bob;
			spin = float3(0, 0, atan2(d.y, d.x));
		} else if (part == 5) {
			p.z += along * along * 3.2 * sin(6.2831853 * (beat * 2.0 + 0.3 * side));
			p.y += along * along * 2.4 * sin(6.2831853 * (beat + 0.2 * side));
			p.z += bob;
		} else if (part >= 6 && part <= 9) {
			int n = part - 6;
			float fore, lift, hold = n == 0 ? 0.55 : 1.0;
			step_(frac(phase + (side > 0.0 ? 0.5 : 0.0) + 0.29 * n), fore, lift);
			p.x += along * fore * 16.0 * amp * hold;
			p.z += along * (0.35 + 0.65 * along) * lift * 5.5 * amp + bob * (1.0 - along);
			// the slender first pair is a pair of hands: standing, it picks at the sand
			if (n == 0) {
				float pick = max(sin(6.2831853 * (beat + 0.5 * side)), 0.0) * (1.0 - amp);
				p.z += along * along * 4.5 * pick;
				p.x -= along * along * 6.0 * pick;
				p.y -= along * along * 5.0 * pick * side;
			}
		} else {
			p.z += bob + along * 1.2 * sin(6.2831853 * (beat + 0.25 * side));
		}
		return p;
	}
};
