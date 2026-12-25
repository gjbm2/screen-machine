// The wash's sheet: the engine's plane (100 cm, x and y) stood upright along the boat's trail; a point when there is no boat.
// Inputs: Own (cm on the still plane), SeaWake. Returns where the corner goes, cm. Out: At, along the trail and up, m.
FSMBoat b = SMWakeBoat(SeaWake);
At = SM_WASH_FROM + float2(Own.x * 0.01 + 0.5, -(Own.y * 0.01 + 0.5)) * SM_WASH_M;
return b.On > 0 ? float3((b.TrailAt + At.x * b.TrailAhead + SM_WASH_FORE * SMWashNear(b)) * 100, (At.y + @SURFACE_M@) * 100) : float3(0, 0, -1000);
