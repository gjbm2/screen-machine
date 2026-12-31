// own_skin of the discus (aq_scene_fish.fish): its upright bars darken when it is uneasy. Bars (the record's x[2], through g.vertex): 0 faint, as painted; 1 dark.
// Lines0, Lines1 (where three bars each cross the middle, body lengths; w: a bar's half width), Much0, Much1 (how dark each gets: the look's own). Flat: the straight fish's own place, cm (LocalPosition, through g.vertex):
// the skin's LP is scaled for the scale lattice.
// aquarium/tools/planted_discus.py paints the same bars, faint, into the map.
{
	float s = Lines1.w - Flat.x * 0.01, y = Flat.z * 0.01, on = 0.0;                             // Lines1.w: the pivot
	float bow = 0.006 * (1.0 - y * y * 7.7) - 0.02 * y;
	for (int i = 0; i < 6; i++) {
		float at = i < 1 ? Lines0.x : i < 2 ? Lines0.y : i < 3 ? Lines0.z : i < 4 ? Lines1.x : i < 5 ? Lines1.y : Lines1.z;
		float much = i < 1 ? Much0.x : i < 2 ? Much0.y : i < 3 ? Much0.z : i < 4 ? Much1.x : i < 5 ? Much1.y : Much1.z;
		on = max(on, much * (1.0 - smoothstep(Lines0.w * 0.35, Lines0.w * 1.6, abs(s - at - bow))));
	}
	on *= saturate(Bars) * (1.0 - smoothstep(0.30, 0.36, abs(y))) * (1.0 - VC.b) * (1.0 - VC.g);
	base = lerp(base, base * 0.16, on * 0.85);
}
