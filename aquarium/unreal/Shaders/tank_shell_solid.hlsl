// Every solid piece of the shell, one material on instanced cubes and cylinders. An instance's four numbers: its colour, and what it is:
//   0 dry and lit by sums: the stand, the room's wall, rim, lamp bodies, glass edges, walls above the water (the room's light and the lamps' spill)
//   1 glows: a lamp's underside, a lit back panel
//   2 lit by the engine's own lamps, so that things cast shadows on it: the bed of substrate, the grey stand-ins
//   3 wet and lit by sums: painted walls and seams under the water (the lamps as they stand seen from below, their net, the water's colour)
//   4 a cut edge of the glass: it carries the lamps' light, bright under a lamp and fading away from it (its colour is the glass's green)
// Inputs: WP, Cam, N, Data, Time, Level, and the shell's. Outputs: return (emissive), Base.
float3 n = ts.dir(normalize(N));
float kind = Data.w;
Base = 0;
if (kind > 3.5) return Data.rgb * (Level * ts.edge(ts.drawn(WP)));
if (kind > 1.5 && kind < 2.5) {
	Base = Data.rgb;
	return float3(0, 0, 0);
}
if (kind > 0.5 && kind < 1.5) return Data.rgb * Level;
if (kind < 0.5) return Data.rgb * (ts.Room.y + Level * ts.air(ts.drawn(WP), n));
float3 e = ts.Room.y + Level * (ts.Room.w + ts.water(ts.place(WP), n, 1.0));
float3 keep = exp(-ts.Wet.rgb * ts.path(ts.drawn(WP), ts.drawn(Cam)));
// the sheet of water at the front glass (tank_shell_water.hlsl) takes `keep` from everything behind it; the water's own lit colour is put in here
return Data.rgb * e + ts.Veil.rgb * Level * (1.0 - keep) / max(keep, 0.05);
