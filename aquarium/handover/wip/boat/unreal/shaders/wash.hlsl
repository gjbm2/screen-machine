// The bubbles of the wash: white, lit from everywhere, as thick as the plug-in found them (SMWake.usf). Inputs: WP, Cam, Fwd, Near, At, SeaWash.
// The fog adds the water in between. Out: Cover.
float lod = max(log2(max(length(ddx(At)), length(ddy(At))) / 0.014), 0);
Cover = 1 - exp(-SMWashAt(SeaWash, SeaWashSampler, At, lod));
return float3(0.94, 1.24, 1.30) * aq.sky.rgb * aq.sky.w * exp(-(float3(@SIGMA@) - @SIGMA_FOG@) * aq.water_path(WP, Cam, Fwd, Near));
