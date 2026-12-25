// The bubbles of the wash: white, lit from above through one another (SMWake.usf works that out). The fog adds the water in between.
// Inputs: WP, Cam, Fwd, Near, At, SunColor, SeaWash, SeaWake; Depth and Own: how far off is what stands behind, and the sheet itself, cm. Out: Cover.
float lod = max(log2(max(length(ddx(At)), length(ddy(At))) / 0.007), 0);
float3 wash = SMWashAt(SeaWash, SeaWashSampler, At, lod);
Cover = wash.x;
// The cloud is more than a metre thick and the sheet is flat: before a rock or a fish that stands just behind it, only a part of the cloud is there, and none
// where the two meet. Without this the sheet cuts a coral head along a sharp line. The sea's surface and the boat are no such thing: the cloud reaches them.
float3 there = (Cam + (WP - Cam) * (Depth / Own)) * 0.01;
FSMBoat b = SMWakeBoat(SeaWake);
float2 of_boat = abs(SMWakeLocal(b, there.xy));
float high = there.z - @SURFACE_M@;
float solid = b.Here > 0 && of_boat.x < 3.4 && of_boat.y < 1.2 && high > -0.9 ? 0 : 1 - smoothstep(-0.32, -0.2, high);
Cover *= lerp(1, smoothstep(0, 1.2, (Depth - Own) * 0.01), solid);
return SMWashLight(wash, SunColor.rgb * Sun.w, Sky.rgb * Sky.w) * exp(-(float3(@SIGMA@) - @SIGMA_FOG@) * aq.water_path(WP, Cam, Fwd, Near));
