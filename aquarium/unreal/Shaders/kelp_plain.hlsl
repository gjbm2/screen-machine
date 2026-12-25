// The rest of a kelp plant (stipes, floats, growing ends, holdfasts) and the far forest: its own colour, from the vertex, and light through it by its thickness.
// Inputs: VC (rgb its colour, linear; a its thickness to light / 4 sheets). Returns the base colour. Sss: the light from behind; Rough.
Sss = exp(-VC.a * 4.0 * float3(@ABSORB@)) * saturate(VC.rgb * 4.0);
Rough = @ROUGH@;
return VC.rgb;
