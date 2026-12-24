// From what a pixel has in Unreal to what open_ocean_fish_skin.hlsl asks. In a file of its own so that the skin can be run on the processor.
// Inputs: WP, Cam (cm), Fwd, Near (cm: the glass), UpW, SideW (as long as the fish's scale), U0 (along, height), U1 (across, fin), More (seed, shade).
float3 away = WP - Cam;
float far = length(away);
float3 V = -away / max(far, 1e-3);
float Path = max(far - Near / max(dot(-V, Fwd), 0.05), 0) * 0.01;      // the water begins at the glass
float3 Up = normalize(UpW), Side = normalize(SideW);
float4 Skin = float4(U0, U1);
float Seed = More.x, Shade = More.y;
