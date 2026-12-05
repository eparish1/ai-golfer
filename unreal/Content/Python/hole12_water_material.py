"""Versioned procedural freshwater material; no external textures or mesh rebuild."""
import os
import unreal

ASSET_ROOT = os.environ.get("AIGOLFER_GENERATED_ROOT", "/Game/AIGolfer/Generated/Hole12")
NAME="M_CreekWater_V3"

def creek_material():
    override=os.environ.get("AIGOLFER_WATER_MATERIAL")
    if override:
        mat=unreal.EditorAssetLibrary.load_asset(override)
        if not isinstance(mat,unreal.MaterialInterface):
            raise RuntimeError("Expected a water MaterialInterface")
        return mat
    target=ASSET_ROOT+"/"+NAME
    if unreal.EditorAssetLibrary.does_asset_exist(target):
        return unreal.EditorAssetLibrary.load_asset(target)
    assets=unreal.AssetToolsHelpers.get_asset_tools()
    mel=unreal.MaterialEditingLibrary
    mat=assets.create_asset(NAME,ASSET_ROOT,unreal.Material,unreal.MaterialFactoryNew())
    if not mat:
        raise RuntimeError("Could not create creek material")
    try:
        mat.set_editor_property("shading_model",unreal.MaterialShadingModel.MSM_SINGLE_LAYER_WATER)
        mat.set_editor_property("blend_mode",unreal.BlendMode.BLEND_OPAQUE)
        def node(cls):
            return mel.create_material_expression(mat,cls)
        def connect(src,dst,*pins):
            for pin in pins:
                if mel.connect_material_expressions(src,"",dst,pin):
                    return
            raise RuntimeError("Creek shader connection failed: "+str(pins))
        def scalar(v):
            obj=node(unreal.MaterialExpressionConstant)
            obj.set_editor_property("r",v)
            return obj
        def vector(r,g,b):
            obj=node(unreal.MaterialExpressionConstant3Vector)
            obj.set_editor_property("constant",unreal.LinearColor(r,g,b,1))
            return obj
        def prop(obj,p):
            if not mel.connect_material_property(obj,"",p):
                raise RuntimeError("Creek shader property failed: "+str(p))
        def binary(cls,a,b):
            obj=node(cls)
            connect(a,obj,"A")
            connect(b,obj,"B")
            return obj
        add=lambda a,b:binary(unreal.MaterialExpressionAdd,a,b)
        mul=lambda a,b:binary(unreal.MaterialExpressionMultiply,a,b)
        dot=lambda a,b:binary(unreal.MaterialExpressionDotProduct,a,b)
        append=lambda a,b:binary(unreal.MaterialExpressionAppendVector,a,b)
        world=node(unreal.MaterialExpressionWorldPosition)
        clock=node(unreal.MaterialExpressionTime)
        def wave(direction,cycles_per_cm,hz,offset):
            phase=add(add(dot(world,vector(direction[0]*cycles_per_cm,direction[1]*cycles_per_cm,0)),mul(clock,scalar(hz))),scalar(offset))
            obj=node(unreal.MaterialExpressionSine)
            obj.set_editor_property("period",1.)
            connect(phase,obj,"")
            return obj
        # Broad wind ripples, secondary crossing waves, fine capillary detail.
        # Frequencies are cycles/cm: wavelengths from 0.2 to 2.8 meters.
        # Use the same wave for X and Y slopes to maintain directional coherence.
        x,y=scalar(0.),scalar(0.)
        for dx,dy,k,hz,amplitude,offset in (
            (.94,.342,.0036,-.20,.048,.13),
            (.50,.866,.0075,-.39,.042,.37),
            (-.26,.966,.012,-.51,.028,.61),
            (.866,-.50,.023,-.84,.023,.22),
            (-.707,.707,.037,-1.10,.012,.47),
            (.174,.985,.050,-1.43,.010,.73),
        ):
            w=wave((dx,dy),k,hz,offset)
            x=add(x,mul(w,scalar(dx*amplitude)))
            y=add(y,mul(w,scalar(dy*amplitude)))
        normal=node(unreal.MaterialExpressionNormalize)
        connect(append(append(x,y),scalar(1.)),normal,"")
        prop(normal,unreal.MaterialProperty.MP_NORMAL)
        # Dielectric surface: neutral specular, dark base, no metallic tint.
        prop(vector(.003,.005,.004),unreal.MaterialProperty.MP_BASE_COLOR)
        prop(scalar(.255),unreal.MaterialProperty.MP_SPECULAR)
        prop(scalar(0.),unreal.MaterialProperty.MP_METALLIC)
        prop(scalar(.14),unreal.MaterialProperty.MP_OPACITY)
        # Subtle variation in roughness avoids the polished plastic look.
        patches=wave((.707,.707),.0018,-.08,.21)
        prop(add(scalar(.095),mul(patches,scalar(.025))),unreal.MaterialProperty.MP_ROUGHNESS)
        out=node(unreal.MaterialExpressionSingleLayerWaterMaterialOutput)
        # Artistic freshwater coefficients; not measurements of Rae's Creek.
        # Attenuate blue more than green, with moderate suspended sediment.
        connect(vector(.0015,.0020,.0010),out,"ScatteringCoefficients","Scattering Coefficients")
        connect(vector(.0038,.0028,.0055),out,"AbsorptionCoefficients","Absorption Coefficients")
        connect(scalar(.30),out,"PhaseG","Phase G")
        connect(vector(1.,1.,1.),out,"ColorScaleBehindWater","Color Scale Behind Water")
        mel.recompile_material(mat)
    except Exception:
        # Do not cache a half-connected material after a Python error.
        unreal.EditorAssetLibrary.delete_asset(target)
        raise
    unreal.log("AI Golfer: built "+target+" (six-scale freshwater ripples)")
    return mat
