using UnrealBuildTool;

public class SMAquarium : ModuleRules
{
	public SMAquarium(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine" });
		PrivateDependencyModuleNames.AddRange(new string[] {
			"D3D12RHI", "ImageCore", "Json", "Networking", "nvEncode", "Projects", "Renderer", "RenderCore", "RHI", "Sockets" });
		AddEngineThirdPartyPrivateStaticDependencies(Target, "DX12");
	}
}
