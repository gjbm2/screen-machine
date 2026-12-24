// From the mesh and the instance to jellies_move, and back. UV0, UV1: jellies-contract.md section 3. LP: the vertex in the mesh; WP: the same in the
// world, so WP - LP is where the animal is. Old: 0, or 80 in the pass that asks where it was. Eye, Px: the camera, and the tangent of half a pixel.
// VC: from the mesh, a strand's own number, and how many strands it stands for (/ 8): the far meshes have fewer, each of them brighter.
// Out: Nrm; Tell = the light that reaches this animal, how bright a ribbon is here, the part, a number of its own.
JELLY j;
j.row = int(Row + Old + 0.5);
j.seed = Row;
j.form = Form; j.strand = Strand; j.arm = Arm;
j.open(Points);
int part = int(UV1.x + 0.5);
float3 home = WP - LP, eye = Eye - home, at, n = j.axis, way = j.axis, none;
float side = 0.0, wide = 0.0, gain = 1.0;
if (part <= 1) at = j.bell(Points, UV0.x, UV0.y * 6.2831853, part == 1, n, way);
else if (part == 2) { at = j.thread(Points, UV1.y, UV0.x, VC.r, way); side = UV0.y * 2.0 - 1.0; wide = Strand.x; gain = VC.g * 8.0; }
else if (part == 3) at = j.mouth_arm(Points, UV1.y, UV0.x, UV0.y * 2.0 - 1.0, n, way);
else if (part == 4) { at = j.rim(Points, UV0.y * 6.2831853, way); side = UV0.x * 2.0 - 1.0; wide = Rim.x; }
else at = j.skirt(Points, UV0.x, UV0.y * 6.2831853, n);
if (wide > 0.0) {
	// a ribbon turned to the eye, never thinner than a pixel and a bit: it is dimmed instead. Its light is a soft line, twice as wide as `width`.
	float3 look = eye - at, across = cross(way, look);
	float far_ = length(look), end_on = length(across) / max(length(way) * far_, 0.000001);
	float width = wide * j.rad, seen = max(width, far_ * Px * 1.3);
	at = at + across * (side * 2.0 * seen / max(length(across), 0.000001));
	gain = gain * 1.063 * width / seen / max(end_on, 0.6);                                            // seen end on, more of it lies in line
	n = look * (1.0 / max(far_, 0.0001));
}
Nrm = n;
// farther back in the water, dimmer
Tell = float4(clamp(j.light, 0.0, 1.0) * exp(-Far * max(home.x * 0.01, 0.0)), gain, UV1.x, j.die(7.0));
if (j.at(Points, 0).w <= 0.0) at = float3(0.0, 0.0, 0.0);                                    // nobody in this row
return at - LP;
