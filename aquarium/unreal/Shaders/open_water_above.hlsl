		// a plain sky: pale and squeezed together round the rim of the window, deeper overhead
		return lerp(float3(@OW_HORIZON@), float3(@OW_ZENITH@), smoothstep(0.05, 0.85, dir.z));
