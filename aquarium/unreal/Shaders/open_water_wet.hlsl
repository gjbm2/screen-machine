// A thing's own colour as the water shows it: what is lost on the way to the glass, and of the daylight on the way down to it. Inputs: C, WP, Cam, Fwd, Near, Lit.
float3 c = C * ow.tint(ow.water_path(WP, Cam, Fwd, Near));
return Lit > 0.5 ? c * ow.sunk(ow.depth(WP * 0.01)) : c;
