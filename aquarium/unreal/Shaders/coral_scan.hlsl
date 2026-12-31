// A scanned coral's skin. Its map (aquarium/tools/coral_maps.py) holds relief and fine light and dark; the colour is all the colony's own.
float4 map = MapTex.Sample(MapTexSampler, UV);
float3 tsn = float3(map.r * 2 - 1, 1 - map.g * 2, 0);
tsn.z = sqrt(saturate(1 - dot(tsn.xy, tsn.xy)));
float3 skin = Own.rgb * pow(max(map.b * 2, 0.2), 1.35);
