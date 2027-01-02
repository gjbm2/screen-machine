// What the jellyfish's vertex and pixel shaders share: the randomness that belongs to one animal, and the ragged line where its bell ends.
// aquarium/tools/jellies_shader_check.py runs this text and the rest of jellies_*.hlsl on the processor: keep to the few words of HLSL its shim knows.
struct NOISE {
	float own;                                                                                     // the animal's own number

	// The dice must fall the same wherever and whenever they are thrown: in the vertex and in the pixel shader (both ask die(own, 21) how full this
	// animal's arms are, which arm is torn and how thick its gel is), and in every later build of either. A compiler may work x * 127.1 + y * 311.7
	// out in one fused step here and in three there, and the sine times 43758 makes another number of a last bit: in the realism pass's stage 9
	// four of north's twelve animals had other gonads after lines of the pixel shader that throw no dice were changed, and most had other arms and
	// fringes after its inputs were wired another way. `precise` binds the compiler, for this number and for all it is made from.
	float die(float x, float y) { precise float s = sin(x * 127.1 + y * 311.7) * 43758.5453; return frac(s); }
	// Smooth, 0..1, one bump a unit; x comes round again after `per` units, so that nothing shows where the angle starts afresh.
	float bumps(float x, float y, float per) {
		float i = floor(x), j = floor(y), f = x - i, g = y - j;
		float a = i - per * floor(i / per), b = i + 1.0 - per * floor((i + 1.0) / per);
		f = f * f * (3.0 - 2.0 * f);
		g = g * g * (3.0 - 2.0 * g);
		return lerp(lerp(die(a, j), die(b, j), f), lerp(die(a, j + 1.0), die(b, j + 1.0), f), g);
	}
	// Where the bell ends at `turn` (0..1 round), and its eight lobes. x: how far out it goes, as a share of its radius; y: how far this place is
	// from the nearest of the eight notches between the lobes, 0 in it to 1 midway. No two notches alike and none quite where a ruler would put
	// it: each its own depth (some hardly there), a broad shallow dip round each, and the spacing strays. One animal in six carries a healed cleft.
	// (Until the realism pass's stage 5: sixteen and eight even notches, every animal's the same.)
	float2 lobe(float turn, float rag) {
		float x = turn * 8.0 + 0.06 * sin(turn * 18.8495559 + own * 6.0), i = floor(x + 0.5), d = (x - i) * 0.125;
		float h = die(i - 8.0 * floor(i * 0.125), own + 12.0), o = die(own, 14.0), dc = abs(frac(turn - frac(o * 323.1) + 0.5) - 0.5);   // one throw of the dice gives several numbers: a sine is dear on the P4000
		float e = 0.063 * (0.6 + 0.8 * o) * (0.4 + 1.2 * h) * exp(-d * d * 17777.0) + 0.034 * (0.5 + frac(h * 61.7)) * exp(-d * d * 1111.0) + 0.030 * bumps(turn * 41.0, own, 41.0);
		if (frac(o * 61.7) < 0.1667) e = e + 0.24 * exp(-dc * dc * 6944.0) - 0.035 * exp(-(dc - 0.03) * (dc - 0.03) * 6944.0);
		return float2(1.0 - rag * e, saturate(abs(d) * 16.0));
	}
	float edge(float turn, float rag) { return lobe(turn, rag).x; }
};
