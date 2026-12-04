"""Add mapped water meshes to a selected Landscape (or run from scene builder).

Water levels are approximate; use exported overrides if the DEM buries the water.
No automatic terrain modification and no replacement of existing water actors.
"""
import json
import os
from pathlib import Path
import unreal

def build_water_scene(landscape, manifest_path):
    path=Path(manifest_path)
    manifest=json.loads(path.read_text())
    if not manifest.get("water"):
        return
    records=json.loads((path.parent/manifest["water"]).read_text())["bodies"]
    if not records:
        unreal.log_warning("No mapped water bodies in exported course")
        return
    actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    if any(isinstance(a,unreal.GolfWaterSurface) for a in actors.get_all_level_actors()):
        raise RuntimeError("Water actors already exist; inspect or remove manually before rebuilding")
    center,extent=landscape.get_actor_bounds(False)
    origin_z=landscape.get_actor_location().z
    asset_root="/Game/AIGolfer/Generated/Hole12"
    override=os.environ.get("AIGOLFER_WATER_MATERIAL")
    if override:
        mat=unreal.EditorAssetLibrary.load_asset(override)
        if not isinstance(mat,unreal.MaterialInterface):
            raise RuntimeError("Expected a water MaterialInterface asset")
    else:
        target=asset_root+"/M_CreekWater_V2"
        if unreal.EditorAssetLibrary.does_asset_exist(target):
            mat=unreal.EditorAssetLibrary.load_asset(target)
        else:
            assets=unreal.AssetToolsHelpers.get_asset_tools()
            mat=assets.create_asset("M_CreekWater_V2",asset_root,unreal.Material,unreal.MaterialFactoryNew())
            mel=unreal.MaterialEditingLibrary
            mat.set_editor_property("shading_model",unreal.MaterialShadingModel.MSM_SINGLE_LAYER_WATER)
            mat.set_editor_property("blend_mode",unreal.BlendMode.BLEND_OPAQUE)
            def scalar(v):
                obj=mel.create_material_expression(mat,unreal.MaterialExpressionConstant)
                obj.set_editor_property("r",v)
                return obj
            def vector(r,g,b):
                obj=mel.create_material_expression(mat,unreal.MaterialExpressionConstant3Vector)
                obj.set_editor_property("constant",unreal.LinearColor(r,g,b,1))
                return obj
            def prop(node,p):
                if not mel.connect_material_property(node,"",p):
                    raise RuntimeError("Failed water material property")
            prop(vector(.018,.025,.02),unreal.MaterialProperty.MP_BASE_COLOR)
            prop(scalar(.09),unreal.MaterialProperty.MP_ROUGHNESS)
            prop(scalar(.5),unreal.MaterialProperty.MP_SPECULAR)
            prop(scalar(.12),unreal.MaterialProperty.MP_OPACITY)
            # Small moving normal waves, not a displacement or flow simulation.
            def op(cls,a,b):
                obj=mel.create_material_expression(mat,cls)
                if not mel.connect_material_expressions(a,"",obj,"A") or not mel.connect_material_expressions(b,"",obj,"B"):
                    raise RuntimeError("Water wave expression connection failed")
                return obj
            world=mel.create_material_expression(mat,unreal.MaterialExpressionWorldPosition)
            clock=mel.create_material_expression(mat,unreal.MaterialExpressionTime)
            def wave(direction,speed,strength):
                phase=op(unreal.MaterialExpressionAdd,op(unreal.MaterialExpressionDotProduct,world,vector(*direction)),op(unreal.MaterialExpressionMultiply,clock,scalar(speed)))
                sine=mel.create_material_expression(mat,unreal.MaterialExpressionSine)
                if not mel.connect_material_expressions(phase,"",sine,""):
                    raise RuntimeError("Water wave connection failed")
                return op(unreal.MaterialExpressionMultiply,sine,scalar(strength))
            x=wave((.011,.007,0),.55,.055)
            y=wave((-.006,.016,0),-.4,.045)
            normal=op(unreal.MaterialExpressionAppendVector,op(unreal.MaterialExpressionAppendVector,x,y),scalar(1.0))
            prop(normal,unreal.MaterialProperty.MP_NORMAL)
            out=mel.create_material_expression(mat,unreal.MaterialExpressionSingleLayerWaterMaterialOutput)
            def link(node,*pins):
                for pin in pins:
                    if mel.connect_material_expressions(node,"",out,pin):
                        return
                raise RuntimeError("Water material input unavailable: "+str(pins))
            link(vector(.0012,.0022,.0017),"ScatteringCoefficients","Scattering Coefficients")
            link(vector(.006,.0035,.0045),"AbsorptionCoefficients","Absorption Coefficients")
            link(scalar(.15),"PhaseG","Phase G")
            link(vector(1,1,1),"ColorScaleBehindWater","Color Scale Behind Water")
            mel.recompile_material(mat)
    for body in records:
        vertices=[unreal.Vector(*v) for v in body["vertices_cm"]]
        actor=actors.spawn_actor_from_class(unreal.GolfWaterSurface,
            unreal.Vector(center.x,center.y,origin_z),unreal.Rotator())
        if not actor:
            raise RuntimeError("Water actor spawn failed")
        actor.set_actor_label("AI Golfer - Water "+body["id"])
        if not actor.build_surface(vertices,body["triangles"],mat):
            actors.destroy_actor(actor)
            raise RuntimeError("Invalid exported water mesh: "+body["id"])
        if body["visible_center_fraction"]<.7:
            unreal.log_warning("Likely partially buried water: "+body["id"])
    unreal.log("Created "+str(len(records))+" mapped water surfaces; inspect waterlines and save manually.")

if __name__=="__main__":
    root=Path(unreal.Paths.project_dir()).resolve().parent
    path=Path(os.environ.get("AIGOLFER_LANDSCAPE_MANIFEST",str(root/"data/unreal/hole12/landscape.json")))
    actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    selected=[a for a in actors.get_selected_level_actors() if isinstance(a,unreal.Landscape)]
    if len(selected)!=1:
        raise RuntimeError("Select exactly one Landscape")
    build_water_scene(selected[0],path)
