// From the mesh and the instance to burrow_move. Tell: (slope x, slope y of what has been added, how much of it is pushed sand, 0).
BURROW a;
a.heap = float4(saturate(Phase * 2.0) * 60.0 - 20.0, K.x * 20.0, Amp * 6.0, Pamp); a.shut = Pect * 2.0; a.seed = Seed;
a.spoil = float3(K.y * 50.0, K.z * 20.0, max(Bend, 0.0) * 3.4);
float h = a.height(LP.xy) * VC.r, e = 0.25;
Tell = float4((a.height(LP.xy + float2(e, 0)) - a.height(LP.xy - float2(e, 0))) / (2.0 * e) * VC.r,
              (a.height(LP.xy + float2(0, e)) - a.height(LP.xy - float2(0, e))) / (2.0 * e) * VC.r, saturate(a.load(LP.xy) * 1.4) * VC.r, a.heap.x + 20.0);
return Ez * h;
