// The film tool's grey bird, for the bubbles' own test level: every point from a recording (tools/bubbles_engine.py, T_Bubbles_Birds).
// Rows 0 and 1: each point's colour and its place on the resting bird, w: its normal packed into one number. From row 2 the frames, one row a bird.
// The last texel of a frame's row: how much air the coat holds, whether the bird is there. At: the frame, with its fraction.
// Out: N (world), Colour (w: the coat), Rest and RestN (cm; x toward the tail, z up).
struct SMBird { float3 way(float w) { float y = floor(w / 2048.0), x = w - 2048.0 * y; float2 e = float2(x, y) / 1023.5 - 1.0; float3 n = float3(e, 1.0 - abs(e.x) - abs(e.y));
	if (n.z < 0.0) n.xy = (1.0 - abs(n.yx)) * float2(n.x >= 0.0 ? 1.0 : -1.0, n.y >= 0.0 ? 1.0 : -1.0); return normalize(n); } };
SMBird sb;
int i = int(floor(UV.x)), f = int(floor(At)), r = 2 + f * @BIRDS@ + int(Who + 0.5);
float4 c = Birds.Load(int3(i, 0, 0)), rest = Birds.Load(int3(i, 1, 0)), a = Birds.Load(int3(i, r, 0)), b = Birds.Load(int3(i, r + @BIRDS@, 0)), s = Birds.Load(int3(@POINTS@, r, 0));
N = lerp(sb.way(a.w), sb.way(b.w), At - f);
Colour = float4(c.rgb, s.x);
Rest = rest.xyz;
RestN = sb.way(rest.w);
if (s.y < 0.5) return float3(0.0, 0.0, -20000.0) - WP;
return lerp(a.xyz, b.xyz, At - f) - WP;
