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
a = p.parse_args(__import__('sys').argv[__import__('sys').argv.index('--')+1:])
assert 2 <= a.frames <= 60 and 64 <= a.width <= 512 and 1 <= a.fps <= 120
out = Path(a.output); out.mkdir(parents=True, exist_ok=True)
bpy.ops.object.select_all(action='SELECT'); bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene
try:
    scene.render.engine = 'BLENDER_EEVEE_NEXT'
except TypeError:
    scene.render.engine = 'BLENDER_EEVEE'
scene.render.resolution_x=a.width; scene.render.resolution_y=round(a.width*9/16)
scene.render.resolution_percentage=100; scene.render.fps=a.fps
scene.render.image_settings.file_format='PNG'; scene.render.image_settings.color_mode='RGB'
scene.world.color=(0.08,0.08,0.08)
# Floor
bpy.ops.mesh.primitive_plane_add(size=200, location=(0,0,-1.1)); floor=bpy.context.object
mat=bpy.data.materials.new('Floor'); mat.diffuse_color=(0.15,0.18,0.23,1); floor.data.materials.append(mat)
if a.scene=='Rotating Cube': bpy.ops.mesh.primitive_cube_add(size=1.5,location=(0,0,0)); obj=bpy.context.object
else: bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=12,radius=.85,location=(0,0,0)); obj=bpy.context.object
mat=bpy.data.materials.new('Subject'); mat.diffuse_color=(0.15,0.65,0.9,1) if a.scene=='Rotating Cube' else (0.9,0.35,0.15,1); obj.data.materials.append(mat)
bpy.ops.object.light_add(type='AREA',location=(1,-3,5)); bpy.context.object.data.energy=650; bpy.context.object.data.shape='DISK'; bpy.context.object.data.size=5
bpy.ops.object.camera_add(location=(4,-7,3)); cam=bpy.context.object
direction=obj.location-cam.location; cam.rotation_euler=direction.to_track_quat('-Z','Y').to_euler(); scene.camera=cam
for i in range(a.frames):
    t=i/max(1,a.frames-1)
    if a.scene=='Rotating Cube': obj.rotation_euler[2]=2*math.pi*t; obj.rotation_euler[0]=.35*math.sin(2*math.pi*t)
    elif a.scene=='Orbiting Sphere': obj.location.x=1.5*math.cos(2*math.pi*t); obj.location.y=.5*math.sin(2*math.pi*t)
    else: obj.location.x=-1.8+3.6*t; obj.location.z=.9*abs(math.sin(2*math.pi*t))
    scene.frame_set(i+1); scene.render.filepath=str(out/f'frame_{i:06d}.png'); bpy.ops.render.render(write_still=True)
