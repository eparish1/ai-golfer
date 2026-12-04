using UnrealBuildTool;
using System.Collections.Generic;
public class AIGolferTarget : TargetRules
{
    public AIGolferTarget(TargetInfo Target) : base(Target)
    {
        Type = TargetType.Game;
        DefaultBuildSettings = BuildSettingsVersion.Latest;
        IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
        ExtraModuleNames.Add("AIGolfer");
    }
}
