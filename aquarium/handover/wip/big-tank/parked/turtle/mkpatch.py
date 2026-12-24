import difflib
f='aquarium/unreal/Shaders/bigtank_turtle_move.hlsl'; o=open(f).read(); n=o
R=[("	float phase, amp, gt, bt;\n","	float phase, amp, gt, bt, own;\n"),
("		bt = 0.017453293 * (72.0 - 100.0 * (ramp(0.20, 0.417, p) - ramp(0.86, 1.0, p)));\n",
"""		// (bigtank_turtle.TWIST: on its own flippers it holds them flatter, and turns them over a little past the end of the beat)
		if (own > 0.5) { p += p < 0.02 ? 1.0 : 0.0; bt = 0.017453293 * (44.0 - 66.0 * (ramp(0.12, 0.34, p) - ramp(0.90, 1.02, p))); }
		else bt = 0.017453293 * (72.0 - 100.0 * (ramp(0.20, 0.417, p) - ramp(0.86, 1.0, p)));
"""),
("float spread = 0.42 + 0.30 * flat_;\n","float spread = own > 0.5 ? 0.08 + 0.64 * flat_ : 0.42 + 0.30 * flat_;      // and it trails its hind feet closer (bigtank_turtle.FEET)\n"),
("trimSide = own * 0.45 * lookx","trimSide = own * 0.70 * lookx"),
("	m.phase = Phase;\n	m.amp = mine;\n","	m.phase = Phase;\n	m.own = own;\n	m.amp = mine;\n"),
("1.2566371 and 1.7453293 are the beat's 72 and 100 degrees","`top` and `far` are the beat's 72 and 100 degrees (44 and 66)"),
("	if (trim < 0.0) trim *= 1.0 - mine * (1.0 - (1.2566371 - m.bt) / 1.7453293);","	float top = own > 0.5 ? 0.76794487 : 1.2566371, far = own > 0.5 ? 1.15191731 : 1.7453293;\n	if (trim < 0.0) trim *= 1.0 - mine * (1.0 - (top - m.bt) / far);"),
("	float sa = sin(a), ca = cos(a), s0 = sin(a0), c0 = cos(a0);\n","""	float sa = sin(a), ca = cos(a), s0 = sin(a0), c0 = cos(a0);
	// on its own flippers its hind feet are turned, outer edges down: its fin and its rudder (bigtank_turtle.FEET)
	float tilt = own * 0.69813170 * m.ramp(0.0, 0.10, l) * max(1.0 - 2.2 * flat_, 0.0), st = sin(tilt), ct = cos(tilt), drop = Par2.x * ct - side * xs * st;
	xs = xs * ct + side * Par2.x * st;
"""),
("hip.y + Par2.x + (0.8 * up","hip.y + drop + (0.8 * up"),
("	float3 np = float3(n.x * c0 - n.z * s0, n.y, n.x * s0 + n.z * c0);\n	np.z","	float3 np = float3(n.x * c0 - n.z * s0, n.y, n.x * s0 + n.z * c0);\n	np = float3(np.x * ct + side * np.y * st, np.y * ct - side * np.x * st, np.z);\n	np.z"),
("	v1 = float3(ca, 0.0, -sa);\n	v2 = float3(sa, sl, ca);","	v1 = float3(ca * ct, -side * st, -sa * ct);\n	v2 = float3(sa, sl, ca);"),
]
for a,b in R:
    assert n.count(a)==1,(n.count(a),a); n=n.replace(a,b)
open('aquarium/handover/wip/big-tank/turtle-twist.patch','w').write(''.join(difflib.unified_diff(o.splitlines(1),n.splitlines(1),'a/'+f,'b/'+f)))
open('/tmp/claude-1000/s/509632751876/scratchpad/turtle/new.hlsl','w').write(n)
