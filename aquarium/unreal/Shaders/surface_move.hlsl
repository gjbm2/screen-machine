// How far the waves move a point of the surface's mesh (cm): sideways towards the crests, and up. Inputs: Calm, Hub (the middle of the
// mesh's fan, cm), Own (where the mesh has the point; the boat's own piece of sea is laid about the boat), S0, Phase, SeaMove and SeaWake
// (of this frame or the last).
float2 p = Calm.xy * 0.01;
float spacing = @FINE@ > 0 ? 0.04 : length(Calm.xy - Hub.xy) * 0.01 * 0.022;
FSMBoat boat = SMWakeBoat(SeaWake);
float3 m;
if (SMWakeHolds(boat, p)) {
	m = SMWakeSeaMove(SeaMove, SeaMoveSampler, p, spacing, SeaWake.SampleLevel(SeaWakeSampler, float3(p / SM_WAKE_M, 0), 0).w);
	m.z += SeaWake.SampleLevel(SeaWakeSampler, float3((p + m.xy) / SM_WAKE_M, 0), max(log2(spacing * 10), 0)).x;
	// round the boat a finer sheet shows its waterline (M_SurfaceNear): this one steps back behind it
	float2 at = abs(SMWakeLocal(boat, p));
	m.z += @FINE@ > 0 ? 0 : 0.04 * boat.Here * saturate((3.5 - at.x) / 0.3) * saturate((1.7 - at.y) / 0.3);
} else {
	m = SMSeaMove(SeaMove, SeaMoveSampler, p, spacing);
}
m.z += SMSeaSwell(SeaMove, p, S0, Phase).x;
return m * 100.0 + Calm - Own;
