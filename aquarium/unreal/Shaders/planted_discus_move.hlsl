// own_move of the discus (aq_scene_fish.fish): its long back and belly fins. aquarium/tools/planted_discus.py gives its numbers and runs this text for the stills.
// Inputs of its own: Raised (the record's x[3]: 0 laid back .. 1 spread, as it shows itself), Press (x[4], -1..1: + lifts the nose: how hard, and which way, the
// soft rear edges ripple), Back and Belly (the outline of the flesh under the fins, body lengths, as cubics of the place along the body: a + s (b + s (c + s d))).
// The mesh has the fins spread. Behind s 0.46 their edge ripples: a wave runs tailward, the harder the more it presses; pressed the other way it runs forward.
if (Part.y > 1.5 && Part.y < 3.5) {
	bool above = Part.y < 2.5;
	float4 O = above ? Back : Belly;
	float at = p.z + Body.x, z = clamp(at, 0.2, 0.82), way = above ? 1.0 : -1.0;
	float h = max((p.y - (O.x + z * (O.y + z * (O.z + z * O.w)))) * way, 0.0);           // how far out from the flesh
	float down = 1.0 - saturate(Raised);
	p.y -= way * h * 0.20 * down;
	p.z += h * 0.22 * down;
	float push = clamp(Press * -way, -1.0, 1.0);                                             // the top fin runs tailward to press the nose down, the belly fin to lift it
	float tailward = 0.45 + 0.55 * max(push, 0.0), forward = 0.55 * max(-push, 0.0);
	tailward *= 1.0 - max(-push, 0.0);
	float turn = 6.2831853 * (Phase * 2.0 + (above ? 0.0 : 0.37)), k = 6.2831853 * (at - 0.46) / 0.34;
	float grow = 0.0895 * max(at - 0.46, 0.0), far = pow(min(h / 0.10, 1.4), 1.3);          // 0.034 lengths of swing at the hind end, a tenth of a length out
	p.x += grow * far * (tailward * sin(turn - k) + forward * sin(turn + k));
	bz.x += grow * far * 18.4799567 * (forward * cos(turn + k) - tailward * cos(turn - k));
	by.x += way * grow * 13.0 * pow(min(h / 0.10, 1.4), 0.3) * (tailward * sin(turn - k) + forward * sin(turn + k));
}
