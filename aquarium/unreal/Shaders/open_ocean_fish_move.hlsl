// A small fish's one bend and one tail beat, as an offset in its own axes (cm; x to the nose, y its right, z its back).
// No loop: the bend is an arc, written out as far as it matters (0.1 mm on a fish of 18 cm), and the beat lies across it.
// S: the place along the body, 0..1, from the mesh's first coordinates. With LP it says how long this mesh is, so one material serves a fish of any size.
// Inputs: LP, S, Phase (turns), Amp (0..1), Bend (-1..1), each through a PreviousFrameSwitch. Output Turn: how far this slice is turned to its right, rad.
float s = S, u = s - @OF_PIVOT@, Long = -LP.x / u, k = Bend * @OF_BEND@, a = k * u, a2 = a * a;
float along = u * (1 - a2 / 6), across = u * a * 0.5 * (1 - a2 / 12);
float env = Amp * (@OF_A0@ + s * (@OF_A1@ + s * @OF_A2@)), rise = Amp * (@OF_A1@ + 2 * s * @OF_A2@), beat = 6.2831853 * (Phase - s * @OF_WAVE@), sb, cb;
sincos(beat, sb, cb);
across += env * sb;
Turn = a + rise * sb - 6.2831853 * @OF_WAVE@ * env * cb;
float st, ct; sincos(Turn, st, ct);
return float3(-Long * along + st * LP.y, Long * across + ct * LP.y, LP.z) - LP;
