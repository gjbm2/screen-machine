// A shark of the open sea, from the big tank's blacktip: its skin's marks and relief stay, its bronze does not. Behind bigtank_shark_skin.hlsl, `ow` in front.
// A bronze back under green-blue light is olive, whatever the water takes on the way to the eye: so the pigment itself is made steel grey, dark above, pale below.
// Inputs: C (the skin's colour, with the water's loss on it), N (its normal, in the world), Kind (1 a plain part: fins; 2 an eye), WP, Cam, Fwd, Near.
// Output Light: what the water all round sends back from it. The engine's own daylight comes from above, and left the pale belly darker than the sea behind it.
float path = ow.water_path(WP, Cam, Fwd, Near), eye = step(1.5, Kind.x), fin = step(0.5, Kind.x) * (1 - eye);
float3 loss = ow.tint(path) * ow.sunk(ow.depth(WP * 0.01));
float3 was = saturate(C / max(loss, 1e-4));
float grey = dot(was, float3(0.3, 0.5, 0.2)), pale = smoothstep(0.20, 0.46, grey) * (1 - fin * 0.75);
float3 steel = grey * float3(0.90, 1.0, 1.08) * lerp(0.42, 1.25, pale);
steel = lerp(steel, was, eye);
Light = steel * ow.veil(N) * 0.75 * ow.tint(path);
return saturate(steel * loss);
