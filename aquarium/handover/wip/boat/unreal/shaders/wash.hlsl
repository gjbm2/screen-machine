// The bubbles of the wash: white, lit from above through one another (SMWake.usf works that out). The fog adds the water in between.
// Inputs: WP, Cam, Fwd, Near, At, SunColor, SeaWash. Out: Cover.
float lod = max(log2(max(length(ddx(At)), length(ddy(At))) / 0.014), 0);
float3 wash = SMWashAt(SeaWash, SeaWashSampler, At, lod);
Cover = wash.x;
return SMWashLight(wash, SunColor.rgb * Sun.w, Sky.rgb * Sky.w) * exp(-(float3(@SIGMA@) - @SIGMA_FOG@) * aq.water_path(WP, Cam, Fwd, Near));
