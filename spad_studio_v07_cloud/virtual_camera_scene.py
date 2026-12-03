"""Trusted, bundled Blender scene generator. Run ONLY using Blender --background --python."""
import argparse
import math
from pathlib import Path
import bpy

p = argparse.ArgumentParser()
p.add_argument('--scene', choices=['Rotating Cube','Orbiting Sphere','Bouncing Ball'], required=True)
p.add_argument('--output', required=True)
p.add_argument('--frames', type=int, required=True)
p.add_argument('--width', type=int, required=True)
p.add_argument('--fps', type=int, required=True)
p.add_argument('--motion', choices=['Static','Linear','Orbit'], required=True)
p.add_argument('--distance', type=float, required=True)
p.add_argument('--rotation', type=float, required=True)
p.add_argument('--light', type=float, required=True)
a = p.parse_args(__import__('sys').argv[__import__('sys').argv.index('--')+1:])
assert 2 <= a.frames <= 120 and a.width in (128,256,512) and 1 <= a.fps <= 1000
assert 0 <= a.distance <= 3 and 0 <= a.rotation <= 360 and 100 <= a.light <= 1500
out = Path(a.output); out.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene
try:
    scene.render.engine = 'BLENDER_EEVEE_NEXT'
except TypeError:
    scene.render.engine = 'BLENDER_EEVEE'
scene.render.resolution_x=a.width; scene.render.resolution_y=a.width
scene.render.resolution_percentage=100; scene.render.fps=a.fps
scene.render.image_settings.file_format='PNG'; scene.render.image_settings.color_mode='RGB'
scene.world.color=(0.08,0.08,0.08)
# Floor
bpy.ops.mesh.primitive_plane_add(size=200, location=(0,0,-1.1)); floor=bpy.context.object
mat=bpy.data.materials.new('Floor'); mat.diffuse_color=(0.15,0.18,0.23,1); floor.data.materials.append(mat)
if a.scene=='Rotating Cube': bpy.ops.mesh.primitive_cube_add(size=1.5,location=(0,0,0)); obj=bpy.context.object
else: bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=12,radius=.85,location=(0,0,0)); obj=bpy.context.object
mat=bpy.data.materials.new('Subject'); mat.diffuse_color=(0.15,0.65,0.9,1) if a.scene=='Rotating Cube' else (0.9,0.35,0.15,1); obj.data.materials.append(mat)
bpy.ops.object.light_add(type='AREA',location=(1,-3,5)); bpy.context.object.data.energy=a.light; bpy.context.object.data.shape='DISK'; bpy.context.object.data.size=5
bpy.ops.object.camera_add(location=(4,-7,3)); cam=bpy.context.object
direction=obj.location-cam.location; cam.rotation_euler=direction.to_track_quat('-Z','Y').to_euler(); scene.camera=cam
from mathutils import Vector
scene.frame_start=1; scene.frame_end=a.frames
base=Vector((4,-7,3))
for i in range(a.frames):
    t=i/(a.frames-1)
    scene.frame_set(i+1)
    angle=math.radians(a.rotation)*t
    if a.scene=='Rotating Cube': obj.rotation_euler[2]=angle
    elif a.scene=='Orbiting Sphere': obj.location.x=1.5*math.cos(angle); obj.location.y=.5*math.sin(angle)
    else: obj.location.x=-1.8+3.6*t; obj.location.z=.9*abs(math.sin(angle))
    cam.location=base.copy()
    if a.motion=='Linear': cam.location.x+=a.distance*t
    elif a.motion=='Orbit':
        theta=a.distance*t/ math.hypot(base.x,base.y)
        cam.location.x=base.x*math.cos(theta)-base.y*math.sin(theta)
        cam.location.y=base.x*math.sin(theta)+base.y*math.cos(theta)
    cam.rotation_euler=(-cam.location).to_track_quat('-Z','Y').to_euler()
    for ob in (cam,obj):
        ob.keyframe_insert(data_path='location',frame=i+1)
        ob.keyframe_insert(data_path='rotation_euler',frame=i+1)
scene.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=str(out.resolve()))
