// Where a recording of the world has an animal at one of its frames. The recording (aquarium/tools/open_ocean_engine.py tape): two texels an animal, TP_ROWS rows a
// frame: (place cm, its swimming in 24 bits), (its turn, a quaternion). A shark's swimming is whole numbers in the first texel of the animal after it (TP_FINE).
// Inputs: Tape, Who, Size (its scale), At (the frame). Returns its place; Ex Ey Ez: its axes in the world, as long as its scale; Swim: phase, amp, bend, shade.
int x = 2 * int(Who + 0.5), m = clamp(int(floor(At + 0.5)), 0, @TP_FRAMES@ - 1);
int3 t = int3(x % @TP_WIDE@, m * @TP_ROWS@ + x / @TP_WIDE@, 0);
float4 a = Tape.Load(t), q = Tape.Load(t + int3(1, 0, 0));
Ex = float3(1 - 2 * (q.y * q.y + q.z * q.z), 2 * (q.x * q.y + q.w * q.z), 2 * (q.x * q.z - q.w * q.y)) * Size;
Ey = float3(2 * (q.x * q.y - q.w * q.z), 1 - 2 * (q.x * q.x + q.z * q.z), 2 * (q.y * q.z + q.w * q.x)) * Size;
Ez = float3(2 * (q.x * q.z + q.w * q.y), 2 * (q.y * q.z - q.w * q.x), 1 - 2 * (q.x * q.x + q.y * q.y)) * Size;
#if @TP_FINE@
Swim = float4(Tape.Load(t + int3(2, 0, 0)).xyz, 0.0);
#else
uint b = uint(a.w + 0.5);
Swim = float4((b & 1023u) / 1024.0, ((b >> 10) & 15u) / 15.0, (float((b >> 14) & 31u) - 15.0) / 15.0, ((b >> 19) & 31u) / 31.0);
#endif
return a.xyz;
