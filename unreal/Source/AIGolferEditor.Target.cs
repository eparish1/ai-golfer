using UnrealBuildTool;
using System.Collections.Generic;
public class AIGolferEditorTarget : TargetRules
{
    public AIGolferEditorTarget(TargetInfo Target) : base(Target)
    {
        Type = TargetType.Editor;
        DefaultBuildSettings = BuildSettingsVersion.Latest;
        IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
        ExtraModuleNames.AddRange(new string[] {"AIGolfer", "AIGolferEditor"});
    }
}
