// A kelp frond's movement, for one vertex: the world's own rule (aquarium/service/world/kelp.py frond_move; kelp.json set.column: surge, frond, flutter).
// The owner, 27 Dec: "the kelp all moves in perfect unrealistic sync" (every frond of a plant went as one rigid piece, the plants of a TV within a second).
// Now each frond answers the same water by its own make: the swell (ow.carried, the world's own trains, at its plant's top) and the slow surges that roll
// through the forest (felt where the point stands), late by its floats, stiffness and length, its top later than its foot (it bends along its length),
// a stiff one straighter; the canopy at the surface later and less far; its own sway at its own period on top. A blade follows its stem later the further
// out it is (@TRAIL@ s a metre) and flutters at its own rate, more when the water streams past it. Every period is whole in the plug-in's 3000 s clock.
// aquarium/tools/kelp_move_check.py runs this very text beside the Python, in millimetres. `ow` (open_water.hlsl) stands in front of it.
// Inputs: CP (the vertex where nothing moves it, world, cm), Own (the plant: its foot's height, its top's height, the top's x and y, metres in Unreal's
// axes), S (UV1.x: metres from where the blade is tied to its stem, 0 on a stem), Code (UV1.y: 256 * the frond's length in decimetres + its seed 0..255
// + the blade's own seed 0..1), T (the water's clock: this frame's, or the last one's). Returns the offset in the world, cm.
#define WHOLE(w) (6.2831853 * max(floor((w) * 477.46483 + 0.5), 1.0) / 3000.0)
float3 p = CP * 0.01;
float f = saturate((p.z - Own.x) / max(Own.y - Own.x, 0.001));
float g = 0.0;
@SWAY@
float Lq = floor(Code / 256.0);
float seed = floor(Code - 256.0 * Lq);
float bs = Code - 256.0 * Lq - seed;
float Lr = sqrt(max(Lq * 0.1, 0.3) / @LEN@);
float lift = @LIFT0@ + (@LIFT1@ - @LIFT0@) * frac(seed * 0.6180340), stiff = @STIFF0@ + (@STIFF1@ - @STIFF0@) * frac(seed * 0.7548777);
float mid = @FLATE@ * Lr, late = mid * stiff / lift;
float gain = sqrt((1.0 + @W1@ * @W1@ * mid * mid) / (1.0 + @W1@ * @W1@ * late * late));
g += @LIMP@ * (stiff - @STIFF0@) / (@STIFF1@ - @STIFF0@) * (@GEND@ * f - g);
float c = saturate((p.z - (@SURF@ - @CAN0@)) / (@CAN0@ - @CAN1@));
c = c * c * (3.0 - 2.0 * c);
float stemT = T - @LATE@ - late * (1.0 - @UP@ + @UP@ * f) - @CANLATE@ * c;
float tw = stemT - @TRAIL@ * S;
float3 top = float3(Own.z, Own.w, Own.y);
float2 sw = ow.carried(top, tw).xy;
float2 m = sw;
@SURGE@
float hold = 1.0 - @HOLD@ * c;
float3 o = float3(m * (hold * g * gain), 0.0);
// its own sway: an ellipse in a way of its own, waxing and waning, every own period
float w0 = WHOLE(6.2831853 / (@OWNT@ * Lr / sqrt(lift)));
float ph = 6.2831853 * frac(seed * 0.5698403);
float env = 0.55 + 0.45 * sin(WHOLE(w0 / 4.3) * tw + 6.2831853 * frac(seed * 0.2207441));
float a = @OWN@ * Lr * (0.6 + 0.8 * frac(seed * 0.4142136)) * env * pow(max(f, 1e-6), 1.6) * hold;
float s1 = sin(w0 * tw + ph), s2 = 0.5 * sin(6.2831853 * floor(1.31 * floor(w0 * 477.46483 + 0.5) + 0.005) / 3000.0 * tw + 2.0 * ph);     // 1.31 times as often, never on a tie
float turn = 6.2831853 * frac(seed * 0.3247180), ct = cos(turn), st = sin(turn);
o.xy += a * float2(-(st * s1 + ct * s2), ct * s1 - st * s2);
// a blade's flutter: a wave along it at its own rate, stronger as the water streams past it
if (S > 0.0) {
	float2 past = ow.carried(top, stemT).xy - sw;
	float speed = length(past) / max(@TRAIL@ * S, 0.001);
	float amp = @FLM@ * pow(min(S / @REACH@, 1.0), 1.5) * (@STILL@ + (1.0 - @STILL@) * min(speed / @FSPEED@, 1.5));
	float k = floor(bs * 512.0 + 0.5);
	float k2 = k * 197.0 - 512.0 * floor(k * 197.0 / 512.0);              // its rate in exact steps: a whole number of cycles in the clock
	float wave = amp * sin(6.2831853 * (@NB0@ + floor(k2 / 512.0 * @NBR@ + 0.001)) / 3000.0 * T - 6.2831853 * S / @WAVE@ + 6.2831853 * bs);
	float2 r = p.xy - Own.zw;
	float rl = max(length(r), 0.0001);
	o += wave * float3(-r.y / rl * 0.5, r.x / rl * 0.5, 1.0) * 0.8944272;
}
#undef WHOLE
return o * 100.0;
