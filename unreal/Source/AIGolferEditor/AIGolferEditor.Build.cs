using UnrealBuildTool;
public class AIGolferEditor : ModuleRules
{
    public AIGolferEditor(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new string[] {"Core", "CoreUObject", "Engine"});
        PrivateDependencyModuleNames.AddRange(new string[] {"UnrealEd", "Landscape", "Projects"});
    }
}
