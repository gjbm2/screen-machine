#include "HAL/IConsoleManager.h"
#include "Interfaces/IPluginManager.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/Paths.h"
#include "Modules/ModuleManager.h"
#include "ShaderCore.h"
#include "SMProtocol.h"
#include "SMSea.h"
#include "SMSubsystem.h"

DEFINE_LOG_CATEGORY(LogSMAquarium);

/** Without -SMLink the plug-in is only the sea (SMSea.h), a shader and some idle classes: the editor and the Movie Render Queue run as if
 *  it were not there. With it, the engine is told before it starts to use our viewport client. */
class FSMAquariumModule : public IModuleInterface
{
	virtual void StartupModule() override
	{
		AddShaderSourceDirectoryMapping(TEXT("/Plugin/SMAquarium"),
			FPaths::Combine(IPluginManager::Get().FindPlugin(TEXT("SMAquarium"))->GetBaseDir(), TEXT("Shaders")));
		SMSea::Start();
		if (!USMSubsystem::IsAskedFor())
		{
			return;
		}
		GConfig->SetString(TEXT("/Script/Engine.Engine"), TEXT("GameViewportClientClassName"), TEXT("/Script/SMAquarium.SMViewportClient"), GEngineIni);
		// the window that nobody sees: as small as the engine takes
		FCommandLine::Append(TEXT(" -ResX=320 -ResY=180 -ForceRes"));
		FApp::SetHasFocusFunction([] { return true; });		// no window, no focus: the engine would idle
		const auto SetInt = [](const TCHAR* Name, int32 Value)
		{
			if (IConsoleVariable* Var = IConsoleManager::Get().FindConsoleVariable(Name))
			{
				Var->Set(Value, ECVF_SetByCommandline);
			}
		};
		SetInt(TEXT("t.IdleWhenNotForeground"), 0);
		SetInt(TEXT("t.MaxFPS"), 0);
		SetInt(TEXT("r.VSync"), 0);
		// all windows are hidden: the engine would wait for an idle GPU after every frame. Our encoder's places do that job.
		SetInt(TEXT("tick.MinimizedSyncDrawToGPU"), 0);
	}

	virtual void ShutdownModule() override { SMSea::Stop(); }
};

IMPLEMENT_MODULE(FSMAquariumModule, SMAquarium)
