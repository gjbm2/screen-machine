// own_move of the cichlids (aq_scene_fish.fish): the back, anal and belly fins laid back while the fish goes about its day, raised when it shows itself.
// Inputs of its own: Raised (the record's x[3], 0..1), Back and Belly (the outline of the flesh under the fin, body lengths, as a cubic of s: a + s (b + s (c + s d))).
// The mesh has them raised. A ray swings back about its foot: what stood up now trails behind, so the fin gets lower and reaches further back.
{
	float down = 1.0 - saturate(Raised);
	if (Part.y > 1.5 && Part.y < 3.5) {
		float4 O = Part.y < 2.5 ? Back : Belly;
		float z0 = p.z + Body.x, flesh = O.x + z0 * (O.y + z0 * (O.z + z0 * O.w));
		float h = Part.y < 2.5 ? max(p.y - flesh, 0.0) : min(p.y - flesh, 0.0);
		p.y -= h * 0.62 * down;
		p.z += abs(h) * 0.42 * down;
	} else if (Part.y > 5.5) {
		float h = min(p.y - (Belly.x + 0.32 * (Belly.y + 0.32 * (Belly.z + 0.32 * Belly.w))), 0.0);      // the belly fins fold up against the belly
		p.y -= h * 0.66 * down;
		p.z += abs(h) * 0.38 * down;
		p.x -= p.x * 0.35 * down * saturate(abs(h) * 12.0);
	}
}
