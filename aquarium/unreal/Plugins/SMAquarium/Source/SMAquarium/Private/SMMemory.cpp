#include "SMMemory.h"

#include "ID3D12DynamicRHI.h"

double SMVideoMemoryMb()
{
	// the card is found once and kept for the life of the process (never released: nothing to gain at exit)
	static IDXGIAdapter3* Adapter = nullptr;
	static bool bLooked = false;
	if (!bLooked)
	{
		bLooked = true;
		ID3D12Device* Device = GetID3D12DynamicRHI()->RHIGetDevice(0);
		TRefCountPtr<IDXGIFactory4> Factory;
		if (Device && SUCCEEDED(CreateDXGIFactory1(IID_PPV_ARGS(Factory.GetInitReference()))))
		{
			Factory->EnumAdapterByLuid(Device->GetAdapterLuid(), IID_PPV_ARGS(&Adapter));
		}
	}
	DXGI_QUERY_VIDEO_MEMORY_INFO Info = {};
	if (!Adapter || FAILED(Adapter->QueryVideoMemoryInfo(0, DXGI_MEMORY_SEGMENT_GROUP_LOCAL, &Info)))
	{
		return -1.0;
	}
	return double(Info.CurrentUsage) / (1024.0 * 1024.0);
}
