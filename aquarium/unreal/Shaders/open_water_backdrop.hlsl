// Endless water behind everything, where the fog's own reach ends: what the fog has not yet given of this same light. Inputs: WP, Cam, Fwd, Near.
return ow.veil(normalize(WP - Cam)) * ow.tint(min(ow.water_path(WP, Cam, Fwd, Near), @OW_FAR@) + @OW_NEUTRAL@);
