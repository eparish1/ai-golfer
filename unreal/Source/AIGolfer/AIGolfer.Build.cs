using UnrealBuildTool;
public class AIGolfer : ModuleRules
{
    public AIGolfer(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "InputCore", "ProceduralMeshComponent", "Landscape", "Json", "HTTP" });
    }
}
