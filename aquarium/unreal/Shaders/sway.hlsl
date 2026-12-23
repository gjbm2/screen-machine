// Soft coral bending with the surge: the same water movement that carries the fish and the specks, a little late.
// Inputs: WP (cm), Height (cm above the colony's base), R (sway 0..1), S0 (direction x y, amplitude cm, wavenumber),
// PhaseNow (rad), Current (cm/s, x y), Bend (tip angle at full surge rad, lag rad, ripple share), Rand. Returns cm.
float u = aq.surge(WP, S0, PhaseNow, Bend.y + (Rand - 0.5) * 0.35) / 27.0;
// three ripples to a swell: a whole number, so that the phase may wrap, and not Time, whose last frame the engine gets wrong
float r2 = Bend.z * sin(3.0 * PhaseNow + Rand * 6.2831853 - WP.x * 0.09 - Height * 0.12);
float a = R * Bend.x * (u + 0.45 * r2 + dot(Current, S0.xy) * 0.012);
float side = R * Bend.x * 0.35 * r2;
return float3(S0.xy * sin(a) + float2(-S0.y, S0.x) * side, cos(a) - 1.0) * Height;
