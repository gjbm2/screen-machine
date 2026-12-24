// The big tank's sand and its built rock: one photographed tile laid on from three sides. Vertex colour: r how open to the light.
// Inputs: WP, Cam, Fwd, Near; ColourTex, NormalTex; VC; Tint (rgb, w tiles a metre); Face (relief, roughness, how blotched, specular).
float path = bt.path(WP, Cam, Fwd, Near);
#if defined(LUMEN_CARD_CAPTURE)
path = 2.0;
#endif
float3 p = WP * 0.01, q = p * Tint.w;
float3 n = normalize(Parameters.TangentToWorld[2]);
float3 w = pow(abs(n), 5.0);
w /= w.x + w.y + w.z;
float3 base = ColourTex.Sample(ColourTexSampler, q.yz).rgb * w.x + ColourTex.Sample(ColourTexSampler, q.xz).rgb * w.y + ColourTex.Sample(ColourTexSampler, q.xy).rgb * w.z;
float2 nx = UnpackNormalMap(NormalTex.Sample(NormalTexSampler, q.yz)).xy, ny = UnpackNormalMap(NormalTex.Sample(NormalTexSampler, q.xz)).xy, nz = UnpackNormalMap(NormalTex.Sample(NormalTexSampler, q.xy)).xy;
Nrm = normalize(n + (float3(0, nx) * w.x + float3(ny.x, 0, ny.y) * w.y + float3(nz, 0) * w.z) * Face.x);
float blotch = bt.noise(q.xy * 0.9 + q.z * 0.7) * 0.6 + bt.noise(q.xy * 3.1 + q.z * 2.3 + 7.0) * 0.4;
base *= Tint.rgb * lerp(1.0, 0.45 + 1.1 * blotch, Face.z) * lerp(0.45, 1.0, VC.r);
base *= lerp(1.0, 0.6, smoothstep(11.0, 19.0, p.x));                   // far back the floor is darker, so its far edge is lost in the water (.35 until the spots'
                                                                       // light was spread over 6 to 18 m: with both, the sand ended in an edge 14 m in)
float3 loss = bt.tint(path);
Rough = Face.y;
Spec = Face.w * loss.g;
Ao = VC.r;
return saturate(base * loss);
