// own_skin of the planted view's tetras (aq_scene_fish.fish, the material "Tetra"): the blue stripe shines by itself, at a distance, whichever way the fish faces.
// Its light is its platelets': the guanine plates of a neon's stripe lean up towards the light, so they mirror the lit surface above, not the dark wall beside the
// fish as fish_skin.hlsl's upright silver does; and they are thin films, so what they mirror is coloured: a saturated cobalt to cyan, not white.
// The maps mark the stripe by its metal (orm.b) above 0.9 (planted_tetra.py paints it so; the silver belly stays at 0.8).
// Stripe: x how much of the surface's light the stripe mirrors, wherever it faces (0..1), y its own gain on the base colour, z how far its colour goes to
// the films' blue (0..1). Runs after the water piece (aq is set), before orm is read: fish_skin then colours the mirror by this base.
{
	float stripe = smoothstep(0.88, 0.96, OrmTex.Sample(OrmTexSampler, UV).b);
	float lit = aq.room.x * Stripe.x;
	aq.room.y = lerp(aq.room.y, lit, stripe);
	aq.room.z = lerp(aq.room.z, lit, stripe);
	// a thin film mirrors in colour: what the stripe's platelets give back is cobalt to cyan, not the lamp's white (run 5, round 3: fish_skin colours its
	// mirror only half way to the base, so with white light it stayed a pale cyan)
	float wl = dot(aq.warm.rgb, float3(0.2126, 0.7152, 0.0722));
	aq.warm.rgb = lerp(aq.warm.rgb, float3(0.08, 0.55, 1.0) * (1.9 * wl), stripe * Stripe.z);
	float l = dot(base, float3(0.2126, 0.7152, 0.0722));
	base = lerp(base, float3(0.03, 0.30, 1.0) * l * 2.4, stripe * Stripe.z);
	base *= 1.0 + Stripe.y * stripe;
}
