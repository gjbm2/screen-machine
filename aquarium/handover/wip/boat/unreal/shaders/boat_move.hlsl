// The boat's mesh rides the sea that the plug-in works out for it (SMWake.usf, Ride), and its propeller turns. Returns the offset in the
// mesh's own cm (it is 100 long and 5.6 m when placed). Inputs: LP (cm on the still mesh, x to the bow, y right, z up), VC (r propeller,
// g how far a weed's point swings), SeaWake (of this frame or the last), NowWake (always this frame's), Clock.
FSMBoat b = SMWakeBoat(SeaWake), now = SMWakeBoat(NowWake);
float3 q = LP * 0.056, o = q;
if (VC.r > 0.5) {
	// Blurred over a sixtieth of a second, as an eye sees it: a new angle within it each frame, and the antialiasing adds them up. Both
	// frames get the same one, or it would follow the blades round. Three blades: a third of a turn is a whole one.
	float blur = min(now.Rps / 60.0, 0.3333), a = now.Turn + 6.2831853 * blur * (frac(float(View.StateFrameIndex) * 0.61803399) - 0.5);
	float s, c;
	sincos(a, s, c);
	float2 r = float2(q.y, q.z + 0.37);
	o.yz = float2(r.x * c - r.y * s, r.x * s + r.y * c - 0.37);
} else {
	// the weed swings with the waves that wash along the hull, more when it is under way
	float swing = 0.085 * VC.g;
	o += swing * float3(-0.5 * saturate(now.Rps / 4), 0.5 * sin(1.9 * Clock + 3.1 * q.x + 7 * q.z), 0.35 * sin(2.3 * Clock + 4.7 * q.x));
}
o += float3(-b.Pitch * o.z, -b.Roll * o.z, b.Heave + b.Pitch * o.x + b.Roll * o.y);
return (o - q) / 0.056;
