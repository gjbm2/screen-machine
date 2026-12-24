// Every solid piece of the shell, one material on instanced cubes and spheres, lit by the engine's own lamps (so what stands in the tank casts
// its shadow on them). An instance's four numbers: its colour, and what it is:
//   0 plain: the walls, the silicone in the corners, the dark line where the water meets a wall
//   1 glows: a lit back panel
//   2 the bed: grains
//   3 a grey stand-in at its true place: its vertices are squashed as a view's own things are (tank_shell_squash.hlsl, in the world position offset)
// Emissive: the light with no direction, that the water (or, in the air, the painted walls) throws about; TS_FILL of it, for Lumen adds its own.
// Inputs: WP, Data, Time, Level, and the shell's. Outputs: return (emissive), Base.
float3 q = ts.drawn(WP);
float kind = Data.w;
Base = 0;
if (kind > 0.5 && kind < 1.5) return Data.rgb * Level;
Base = Data.rgb;
if (kind > 1.5 && kind < 2.5) {
	float3 p = ts.place(WP);
	float2 g = floor((p.z > -0.004 ? p.xy : p.xz) / 0.0045);                 // the bed in section against the glass shows its grains too
	Base *= 0.72 + 0.5 * frac(sin(dot(g, float2(127.1, 311.7))) * 43758.5453);
}
float amb = (ts.wet(q) ? @TS_GLOW@ * ts.Ends.w : 0.16 * 0.27 * ts.Mist.w) * Level;
return Base * (@TS_ROOM@ + @TS_FILL@ * amb);
