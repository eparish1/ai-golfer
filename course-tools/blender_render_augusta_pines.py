"""Offline Blender comparison of actual Augusta pine GLBs in a prepared course crop.

blender -b -t 6 --python course-tools/blender_render_augusta_pines.py -- \
    /path/to/back-nine-smooth/landscape.json /path/to/baseline-glbs \
    /path/to/candidate-glbs /path/to/output --hole 12
"""
import argparse
import json
from pathlib import Path
import sys
import runpy

import bpy
from mathutils import Vector
import numpy as np

FORMS=("column","ridge","fan")
GOLDEN=2.399963229728653


def heightfield(root,m):
    xspan,yspan=np.array(m["extent_cm"])/100
    size=m["size"]
    raw=np.fromfile(root/m["heightmap_raw"],dtype="<u2").reshape(size,size)
    h=(raw.astype(np.float32)-32768.)*m["scale"][2]/12800.
    def sample(x,y):
        col=np.clip((x/xspan+.5)*(size-1),0,size-1)
        row=np.clip((.5-y/yspan)*(size-1),0,size-1)
        c0,c1=np.floor(col).astype(int),np.ceil(col).astype(int)
        r0,r1=np.floor(row).astype(int),np.ceil(row).astype(int)
        u,v=col-c0,row-r0
        return ((1-u)*h[r0,c0]+u*h[r0,c1])*(1-v)+((1-u)*h[r1,c0]+u*h[r1,c1])*v
    return sample


def world(p):
    return Vector((p[0]/100.,-p[1]/100.,p[2]/100.))


def simple_material(name,color,roughness):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    bsdf=mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value=(*color,1)
    bsdf.inputs["Roughness"].default_value=roughness
    return mat


def mesh_object(name,points,faces,collection):
    asset=bpy.data.meshes.new(name)
    asset.from_pydata(points,[],faces)
    asset.update()
    obj=bpy.data.objects.new(name,asset)
    collection.objects.link(obj)
    return obj


def scene_geometry(scene,root,m,camera,forward):
    sample=heightfield(root,m)
    extent=np.array(m["extent_cm"])/100
    w,h=np.array(m["surface_extent_cm"])/100
    xlo,xhi=max(-extent[0]/2,camera.x-268),min(extent[0]/2,camera.x+268)
    ylo,yhi=max(-extent[1]/2,camera.y-268),min(extent[1]/2,camera.y+268)
    n=260
    x,y=np.meshgrid(np.linspace(xlo,xhi,n),np.linspace(ylo,yhi,n))
    xy=np.transpose([x.ravel(),y.ravel()])
    z=sample(x.ravel(),y.ravel())
    points=np.column_stack([xy,z])
    faces=[(j*n+i,j*n+i+1,(j+1)*n+i+1,(j+1)*n+i) for j in range(n-1) for i in range(n-1)]
    land=mesh_object("Course DEM crop",points.tolist(),faces,scene.collection)
    for p in land.data.polygons:
        p.use_smooth=True
    uv=land.data.uv_layers.new(name="Course UV")
    uv_values=np.empty((len(land.data.loops),2),dtype=np.float32)
    for i,loop in enumerate(land.data.loops):
        p=points[loop.vertex_index]
        uv_values[i]=(p[0]/w+.5,p[1]/h+.5)
    uv.data.foreach_set("uv",uv_values.ravel())
    material=simple_material("Translated course colors",(.11,.16,.07),.96)
    nodes,links=material.node_tree.nodes,material.node_tree.links
    texture=nodes.new("ShaderNodeTexImage")
    texture.image=bpy.data.images.load(str(root/m["surface_texture"]),check_existing=True)
    texture.extension="EXTEND"
    links.new(texture.outputs["Color"],nodes.get("Principled BSDF").inputs["Base Color"])
    land.data.materials.append(material)
    bundle=root/"water-smooth-install.json"
    if bundle.is_file():
        wet=simple_material("Illustrative water surface",(.047,.09,.106),.26)
        for b in json.loads(bundle.read_text())["bodies"]:
            pts=[world(p) for p in b["vertices_cm"]]
            # Unreal Y south is flipped into Blender Y north.
            faces=np.array(b["triangles"]).reshape(-1,3)[:,::-1]
            mesh=mesh_object("Mapped water",pts,faces.tolist(),scene.collection)
            mesh.data.materials.append(wet)
    return sample


def source_glbs(pkg,collection):
    meshes=[]
    for form in FORMS:
        before=set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(pkg/f"pine_{form}.glb"))
        imported=[o for o in bpy.data.objects if o not in before and o.type=="MESH"]
        if len(imported)!=1:
            raise RuntimeError(f"Expected exactly one mesh for {form}")
        obj=imported[0]
        # Match the game's opacity threshold; the GLB builder preview is .35.
        for material in obj.data.materials:
            if "Canopy" in material.name:
                for n in material.node_tree.nodes:
                    if n.type=="MATH" and n.operation in ("GREATER_THAN","LESS_THAN"):
                        for socket in n.inputs:
                            if not socket.is_linked and abs(socket.default_value-.35)<.0001:
                                socket.default_value=.29
        model_height=max(v.co.z for v in obj.data.vertices)-min(v.co.z for v in obj.data.vertices)
        meshes.append((obj.data,model_height))
        bpy.data.objects.remove(obj,do_unlink=True)
    return meshes


def plant(collection,meshes,records,sample,camera,forward,height_cm,mixed_age):
    count=0
    for form,((mesh,model_height),items) in enumerate(zip(meshes,[records[i::3] for i in range(3)])):
        low=min(v.co.z for v in mesh.vertices)
        for i,t in enumerate(items):
            base=world(t["location_cm"])
            offset=base-camera
            direction=offset.dot(forward)
            lateral=(offset-forward*direction).length
            if not (-22<direction<245 and lateral<max(24,17+direction*1.0)):
                continue
            height=height_cm(t,mixed_age)/100.
            scale=height/model_height
            obj=bpy.data.objects.new("Runtime pine "+str(form),mesh)
            obj.location=(base.x,base.y,float(sample(base.x,base.y))-low*scale)
            obj.rotation_euler.z=-i*GOLDEN
            obj.scale=(scale,)*3
            collection.objects.link(obj)
            count+=1
    return count


def main():
    p=argparse.ArgumentParser()
    p.add_argument("manifest",type=Path)
    p.add_argument("baseline",type=Path)
    p.add_argument("candidate",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--hole",type=int,default=12)
    p.add_argument("--edge-view",action="store_true")
    opt=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    opt.output.mkdir(parents=True,exist_ok=True)
    root=opt.manifest.parent
    m=json.loads(opt.manifest.read_text())
    h=next(h for h in m["holes"] if h["number"]==opt.hole)
    cam=world(h["tee"]["location_cm"])
    target=world(h["green_cm"])
    planar=target-cam
    planar.z=0.
    direction=planar.normalized()
    right=Vector((direction.y,-direction.x,0))
    if opt.edge_view:
        # Stand at the edge of the actual playing corridor and look
        # toward the wooded backdrop (never reposition the trees).
        cam+=direction*24+right*18
        sample=heightfield(root,m)
        cam.z=float(sample(cam.x,cam.y))+1.65
        target+=right*18+Vector((0,0,9))
    else:
        cam.z+=.55
        target.z+=1.8
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.render.engine="CYCLES"
    scene.cycles.samples=36
    scene.cycles.use_denoising=False
    scene.cycles.transparent_max_bounces=12
    scene.render.resolution_x=920
    scene.render.resolution_y=540
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG"
    scene.world=bpy.data.worlds.new("Offline hazy summer sky")
    scene.world.use_nodes=True
    background=scene.world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value=(.57,.70,.85,1.)
    background.inputs["Strength"].default_value=.53
    sun=bpy.data.lights.new("Offline render sun","SUN")
    sun.energy=2.05
    sun.angle=.075
    light=bpy.data.objects.new("Offline render sun",sun)
    light.rotation_euler=(.62,-.41,-.69)
    scene.collection.objects.link(light)
    lens=bpy.data.cameras.new("Eye level fairway")
    lens.lens=28
    lens.clip_end=700
    camera=bpy.data.objects.new("Eye level fairway",lens)
    camera.location=cam
    camera.rotation_euler=(target-cam).to_track_quat("-Z","Y").to_euler()
    scene.collection.objects.link(camera)
    scene.camera=camera
    sample=scene_geometry(scene,root,m,cam,direction)
    policy=Path(__file__).resolve().parents[1]/"unreal/Content/Python/augusta_woodland.py"
    trees=json.loads((root/m["trees"]).read_text())
    functions=runpy.run_path(str(policy))
    records=[t for t in functions["pine_dominant"](trees) if t.get("role")=="pine"]
    for label,pkg in (("before",opt.baseline),("after",opt.candidate)):
        collection=bpy.data.collections.new(label)
        scene.collection.children.link(collection)
        instances=plant(collection,source_glbs(pkg,collection),records,sample,cam,direction,
                        functions["pine_height_cm"],label=="after")
        print(f"{label}: {instances} original pine locations",flush=True)
        scene.render.filepath=str(opt.output/(label+".png"))
        bpy.ops.render.render(write_still=True)
        collection.hide_render=True


if __name__=="__main__":
    main()
