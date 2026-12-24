// The back wall: what the water would look like if it went on, behind the spots (BT_DIM), so that the wall is not seen and the tank falls off into
// the dark (as zoos light and paint theirs). Inputs: WP, Cam, Fwd, Near.
return bt.veil(normalize(WP - Cam)) * bt.tint(bt.path(WP, Cam, Fwd, Near)) * @BT_DIM@;
