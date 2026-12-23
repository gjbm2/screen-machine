// A modelled coral's skin: its own colour texture, turned by the colony's tint.
float3 skin = Own.rgb * BaseTex.Sample(BaseTexSampler, UV).rgb;
float3 tsn = UnpackNormalMap(NormalTex.Sample(NormalTexSampler, UV)).xyz;
