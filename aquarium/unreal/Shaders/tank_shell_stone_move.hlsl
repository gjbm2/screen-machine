// The lumps of a stand-in stone, before the squash. Inputs: P (cm), N, Kind. A stone's shape is its ball's, pushed in and out by up to 2 cm; wood's (5) less, a plain pole's (6) not at all.
return Kind > 3.5 && Kind < 5.5 ? N * ((Kind > 4.5 ? 1.0 : 2.6) * stone.lump(P * 0.01)) : float3(0, 0, 0);
