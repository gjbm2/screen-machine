// The anglerfish's paint for the engine's light (a lit material): its maps, the water's colour lost on the way from the lamps and to the eye beyond
// the fog, the clear web of its fans, and the lure's own pale light, which does not go out with the lamps. Follows deep_sea_water.hlsl.
// Inputs: UV (map), Map, Spec (R open, G roughness, B clearness), Norm (the skin's relief, a normal map: green down), VC (r: part x 32), N (the moved
// surface's world normal, per vertex), WP, Cam (cm), Lure (its light, linear rgb and how bright), Pixel (screen position) and Frame (0..7), for the web's dither.
// Returns base colour; Rough, Ao, Glow, Mask, Nrm (world).
//
// Beside the film's 0:17 to 0:26 (engine stage, round 2): the skin is a dark wet brown with one broad soft sheen over the skull, its relief fine;
// the inside of the mouth is dark, not lit red (the lamps reach in where the skin is shut in: `open` darkens it, as the shadow a lamp cannot cast
// at that size would); the rod is darker than the skin, a thin wet line; the fans are dark see-through webs with paler rays; the pearl is the
// brightest thing in the picture, a round point whose light falls off toward its edge, and blooms.
DSW w;
float3 c = Map.Sample(MapSampler, UV).rgb;
float3 s = Spec.Sample(SpecSampler, UV).rgb;
float path = w.beyond(WP, Cam);
int part = int(VC.r * 255.0 / 32.0 + 0.5);
float3 n = normalize(N);
// the relief: a frame for the map from the screen's own steps (no tangents are carried; the move shader bends the body)
float3 dp1 = ddx(WP), dp2 = ddy(WP);
float2 du1 = ddx(UV), du2 = ddy(UV);
float3 p2 = cross(dp2, n), p1 = cross(n, dp1);
float3 T = p2 * du1.x + p1 * du2.x, B = p2 * du1.y + p1 * du2.y;
float k = rsqrt(max(max(dot(T, T), dot(B, B)), 1e-20));
float3 ts = UnpackNormalMap(Norm.Sample(NormSampler, UV)).xyz;
float relief = part == 7 ? 0.0 : 1.0;
Nrm = normalize(n * ts.z + relief * (T * k * ts.x + B * k * ts.y));
float open = s.r;
Rough = s.g;
Ao = open;
float rod = part == 6 ? 1.0 : 0.0, fan = (part >= 1 && part <= 5) ? 1.0 : 0.0, lure = part == 7 ? 1.0 : 0.0;
// round 4 (engine): the flank in scene light was (0.082, 0.075, 0.078) against the film's fish (0.069, 0.052, 0.057): a grey, a fifth to two fifths
// too bright, red over green 1.10 against 1.33. The map is the shapes stage's; its colour is brought to the film's brown here, as measured.
c *= float3(0.84, 0.70, 0.73);
c *= 0.30 + 0.70 * open;                    // shut in: the mouth, the gill slits, under the jaw
c *= 1.0 - 0.55 * rod;                      // the rod darker than the skin
Rough = lerp(Rough, 0.28, rod);             // and wet, so a lamp draws a line along it
c *= 1.0 - 0.65 * fan * (1.0 - 0.6 * s.b);  // the fans' web dark; their rays (less clear) keep more of the map (round 4: the tail read as a pale sail at 0.45)
Rough = lerp(Rough, max(Rough, 0.55), fan);  // a fin's web is thin skin, not a wet gloss: the key lamp drew the tail's top white
float3 V = normalize(Cam - WP);
float facing = saturate(dot(n, V));
Glow = Lure.rgb * Lure.w * lure * (0.7 + 1.3 * pow(facing, 1.5));      // brightest where it faces the eye, falling off to its rim
// the fans' web is clear where the mesh says it is a fan (VC.a: 0 on the skin, 1 on the web, the tail's skin running out onto its fan) and the map
// says how clear (the rays less): a dither that moves each frame (Frame), which the upscaler averages into a see-through web. Round 3's was the map's
// alone, fixed on the screen: the skin's own patches of clearness showed as a screen door over the whole body.
float r = frac(52.9829189 * frac(dot(floor(Pixel) + Frame * float2(47.0, 17.0), float2(0.06711056, 0.00583715))));
// round 4: a still (one sample) showed the dither as a dark screen over the dorsal fan at 0.85; at 0.45 the web is mostly shut, dark, and the
// gaps between its rays still let the water through
Mask = r > 0.45 * s.b * VC.a ? 1.0 : 0.0;
return c * w.tint(2.0 * path) * (1.0 - 0.6 * lure);
