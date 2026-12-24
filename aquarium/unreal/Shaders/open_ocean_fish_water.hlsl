// The questions of open_ocean_fish_skin.hlsl answered by the scene's own water (`ow`, open_water.hlsl, which stands in front of this), in place of open_ocean_light.hlsl.
// The engine's fog adds the haze before the fish, so only the rest of the colour's loss is taken here.
float Deep = ow.depth(WP * 0.01);
// the sun's light as the waves gather it, moving over backs and flanks: whole on what is matt, OF_RIPPLE of it on the silver, whose light is a mirror's for the most part
float3 Net = @OF_NET@;
// a flank is no flat glass: it blurs the surface's round window over some 20 degrees, so the window starts lower in it than in ow.room
float3 Window = float3(@OW_ZENITH@) * ow.sky.rgb * ow.sky.w * ow.daylight(Deep);
// and skin over silver gives back under half of what shines straight at it (the owner's picture: a flash is .15 .57 .56, never white)
// the glow of the water at a fish's side is light from above as well: what its school keeps off it (Shade), it keeps off that too, by OF_DARK
#define FISH_ROOM(d) (1 - @OF_DARK@ * Shade) * lerp(ow.veil(d), ow.room(d, Deep) + Window * (smoothstep(0.25, 0.90, (d).z) - smoothstep(0.52, 0.92, (d).z)), @OF_SHARE@) * lerp(1, Net, @OF_RIPPLE@)
#define FISH_FALLS(d) ow.lit(d, Deep, Net)
#define FISH_BEHIND(d) ow.veil(d)
#define FISH_SEEN(c, d, path) ((c) * ow.tint(path))
