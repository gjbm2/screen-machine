// The skin and the lumps of a plain river stone, for the shell's own stand-ins (kind 4 of tank_shell_solid.hlsl): value noise in the tank's own metres.
struct STONE {
	float at(float3 c) { return frac(sin(dot(c, float3(127.1, 311.7, 74.7))) * 43758.5453); }
	float noise(float3 p) {
		float3 c = floor(p), f = p - c;
		f = f * f * (3.0 - 2.0 * f);
		float a = lerp(lerp(at(c), at(c + float3(1, 0, 0)), f.x), lerp(at(c + float3(0, 1, 0)), at(c + float3(1, 1, 0)), f.x), f.y);
		float b = lerp(lerp(at(c + float3(0, 0, 1)), at(c + float3(1, 0, 1)), f.x), lerp(at(c + float3(0, 1, 1)), at(c + float3(1, 1, 1)), f.x), f.y);
		return lerp(a, b, f.z);
	}
	float lump(float3 p) { return noise(p / 0.11) + 0.4 * noise(p / 0.047) - 0.7; }                                                // about -0.7 .. 0.7
	float skin(float3 p) { return 0.0060 * noise(p / 0.030) + 0.0028 * noise(p / 0.011) + 0.0010 * noise(p / 0.0042); }            // m
};
STONE stone;
