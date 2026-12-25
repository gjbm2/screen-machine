// A speck of marine snow: a small card turned to the eye, carried by the one current of the scene (Current, cm a second) and sinking, round inside its
// box (BoxAt: its nearest corner, BoxSize: how big each way, cm), so that the water is never emptied.
// Inputs: LP (the card's own corner, cm, the plane mesh: -50..50 in x and y), Home (where the instance stands, cm), Size (cm across), Time (s, this
// frame's or the last one's), Current, BoxAt, BoxSize, Right, Up (the view's). Returns how far to move the vertex (cm).
float3 at = Home + Current.xyz * Time;
at = BoxAt.xyz + (at - BoxAt.xyz - floor((at - BoxAt.xyz) / BoxSize.xyz) * BoxSize.xyz);
float3 corner = (Right * LP.x + Up * LP.y) * (Size / 100.0);
return at + corner - (Home + LP);
