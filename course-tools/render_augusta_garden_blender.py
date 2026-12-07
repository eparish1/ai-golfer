"""Blender offline comparison from exported real game meshes (not an Unreal screenshot).

Usage: blender -b -t 4 -P course-tools/render_augusta_garden_blender.py -- OLD_DIR NEW_DIR OUTPUT_DIR
"""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

options = sys.argv[sys.argv.index("--")+1:]
old, new, out = (Path(x).resolve() for x in options[:3])
out.mkdir(parents=True,exist_ok=True)

def material(name,color):
    m=bpy.data.materials.new(name)
    m.diffuse_color=(*color,1.)
    m.use_nodes=True
    p=m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value=(*color,1.)
    p.inputs["Roughness"].default_value=.86
    return m

def aim(o,target):
    o.rotation_euler=(Vector(target)-o.location).to_track_quat("-Z","Y").to_euler()

def add_plant(folder,role,x,y,height,angle):
    source,=folder.glob(role+"_*.glb")
    before=set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(source))
    meshes=[o for o in bpy.data.objects if o not in before and o.type=="MESH"]
    if len(meshes)!=1:
        raise RuntimeError("Expected one imported mesh per plant")
    mesh=meshes[0]
    mesh.location=(x,y,0.)
    scale=height/max(.01,mesh.dimensions.z)
    mesh.scale=(scale,scale,scale)
    mesh.rotation_euler.z=math.radians(angle)
    if not mesh.data.color_attributes:
        raise RuntimeError("Plant lacks vertex colors")
    m=material("Matte baked vegetation",(.11,.25,.07))
    graph=m.node_tree
    col=graph.nodes.new("ShaderNodeVertexColor")
    col.layer_name=mesh.data.color_attributes[0].name
    graph.links.new(col.outputs["Color"],graph.nodes.get("Principled BSDF").inputs["Base Color"])
    mesh.data.materials.clear()
    mesh.data.materials.append(m)

def render(folder,label,plants,eye,target,lens):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.render.engine="CYCLES"
    scene.cycles.samples=24
    scene.cycles.use_denoising=False
    scene.render.resolution_x=960
    scene.render.resolution_y=600
    scene.render.resolution_percentage=100
    scene.view_settings.view_transform="AgX"
    world=bpy.data.worlds.new("Neutral sky")
    world.use_nodes=True
    world.node_tree.nodes["Background"].inputs[0].default_value=(.46,.55,.64,1)
    world.node_tree.nodes["Background"].inputs[1].default_value=.56
    scene.world=world
    bpy.ops.mesh.primitive_plane_add(size=200)
    ground=bpy.context.object
    mat=material("Grass study",(.10,.16,.04))
    ns=mat.node_tree.nodes
    noise=ns.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value=9.
    noise.inputs["Detail"].default_value=3.
    ramp=ns.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color=(.050,.092,.022,1)
    ramp.color_ramp.elements[1].color=(.15,.235,.043,1)
    tc=ns.new("ShaderNodeTexCoord")
    ls=mat.node_tree.links
    ls.new(tc.outputs["Object"],noise.inputs["Vector"])
    ls.new(noise.outputs["Fac"],ramp.inputs["Fac"])
    ls.new(ramp.outputs["Color"],ns.get("Principled BSDF").inputs["Base Color"])
    ground.data.materials.append(mat)
    for role,x,y,height,angle in plants:
        add_plant(folder,role,x,y,height,angle)
    bpy.ops.object.light_add(type="SUN",location=(-4,-8,6))
    sun=bpy.context.object
    aim(sun,(.2,0.,0.))
    sun.data.energy=2.6
    sun.data.angle=math.radians(3.8)
    sun.data.color=(1.0,.90,.77)
    bpy.ops.object.camera_add(location=eye)
    camera=bpy.context.object
    aim(camera,target)
    camera.data.lens=lens
    scene.camera=camera
    scene.render.filepath=str(out/(label+".png"))
    bpy.ops.render.render(write_still=True)

bed=[
    ("azalea_pink",-.65,-.15,.95,21),("azalea_magenta",.55,.15,1.04,-48),
    ("azalea_pink",1.42,1.0,1.12,91),("azalea_white",2.23,1.1,.98,68),
    ("azalea_white",-1.62,.62,1.13,-140),("camellia_rose",-2.55,1.5,1.45,-25),
    ("teaolive",-.92,1.81,1.4,-52),("azalea_magenta",1.2,2.0,1.25,45),
    ("goldenbell",2.93,1.97,1.30,-22),("holly",3.32,3.0,1.61,62),
    ("pinkdogwood",-1.45,3.5,3.46,106),("holly",0.,3.1,1.64,-30),
]
pocket=[
    ("teaolive",-1.20,0.,1.42,12),("jasmine",.37,.28,1.32,-68),
    ("goldenbell",1.44,1.25,1.30,25),("holly",-.25,1.75,1.48,90),
    ("pinkdogwood",.82,3.55,3.5,43),("camellia_rose",-2.2,1.5,1.21,55),
]
for version,folder in (("before",old),("after",new)):
    if "--after-only" in options and version=="before": continue
    render(folder,"border_"+version,bed,(.00,-7.9,1.69),(.28,.7,.89),49)
    render(folder,"close_"+version,pocket,(.33,-5.75,1.69),(.13,.9,1.03),51)
