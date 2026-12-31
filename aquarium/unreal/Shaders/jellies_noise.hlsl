// What the jellyfish's vertex and pixel shaders share: the randomness that belongs to one animal, and the ragged line where its bell ends.
// aquarium/tools/jellies_shader_check.py runs this text and the rest of jellies_*.hlsl on the processor: keep to the few words of HLSL its shim knows.
struct NOISE {
	float own;                                                                                     // the animal's own number

	float die(float x, float y) { return frac(sin(x * 127.1 + y * 311.7) * 43758.5453); }
	// Smooth, 0..1, one bump a unit; x comes round again after `per` units, so that nothing shows where the angle starts afresh.
	float bumps(float x, float y, float per) {
		float i = floor(x), j = floor(y), f = x - i, g = y - j;
		float a = i - per * floor(i / per), b = i + 1.0 - per * floor((i + 1.0) / per);
		f = f * f * (3.0 - 2.0 * f);
		g = g * g * (3.0 - 2.0 * g);
		return lerp(lerp(die(a, j), die(b, j), f), lerp(die(a, j + 1.0), die(b, j + 1.0), f), g);
	}
	// How far out the bell goes at `turn` (0..1 round), as a share of its radius: eight lobes with a deeper notch between, and no two alike.
	float edge(float turn, float rag) {
		float a = turn * 6.2831853, l = 1.0 - abs(sin(8.0 * a)), n = 1.0 - abs(sin(4.0 * a)), n2 = n * n;
		return 1.0 - rag * (0.030 * l * l * l + 0.055 * n2 * n2 * n2 * n + 0.030 * bumps(turn * 57.0, own, 57.0));
	}
};
