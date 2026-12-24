// The questions of open_ocean_fish_skin.hlsl answered by the scene's own water (`ow`, open_water.hlsl, which stands in front of this), in place of open_ocean_light.hlsl.
// The engine's fog adds the haze before the fish, so only the rest of the colour's loss is taken here.
float Deep = ow.depth(WP * 0.01);
// a flank is no flat glass: it blurs the surface's round window over some 20 degrees, so the window starts lower in it than in ow.room
float3 Window = float3(@OW_ZENITH@) * ow.sky.rgb * ow.sky.w * ow.daylight(Deep);
// and skin over silver gives back under half of what shines straight at it (the owner's picture: a flash is .15 .57 .56, never white)
#define FISH_ROOM(d) lerp(ow.veil(d), ow.room(d, Deep) + Window * (smoothstep(0.25, 0.90, (d).z) - smoothstep(0.52, 0.92, (d).z)), 0.42)
#define FISH_FALLS(d) ow.lit(d, Deep, 1)
#define FISH_BEHIND(d) ow.veil(d)
#define FISH_SEEN(c, d, path) ((c) * ow.tint(path))
