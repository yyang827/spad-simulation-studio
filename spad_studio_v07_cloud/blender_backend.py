"""Bounded subprocess rendering for trusted built-in Blender scenes only."""
import os
import shutil
import subprocess
from pathlib import Path
import cv2
import numpy as np

SCENES=('Rotating Cube','Orbiting Sphere','Bouncing Ball')

def blender_executable():
    candidate=os.environ.get('BLENDER_EXECUTABLE','blender')
    if Path(candidate).is_file(): return candidate
    return shutil.which(candidate)

def render_builtin(scene_name, frames, width, fps, output_dir, timeout=180):
    if scene_name not in SCENES: raise ValueError('Unknown built-in scene')
    if not 2 <= frames <= 60 or width not in (128,256,512) or not 1 <= fps <= 120:
        raise ValueError('Invalid scene settings')
    exe=blender_executable()
    if not exe: raise RuntimeError('Blender is not installed on this server. See README for local and cloud setup.')
    script=Path(__file__).with_name('blender_scene.py')
    cmd=[exe,'--background','--factory-startup','--python',str(script),'--','--scene',scene_name,'--output',str(output_dir),'--frames',str(frames),'--width',str(width),'--fps',str(fps)]
    try:
        result=subprocess.run(cmd,capture_output=True,text=True,timeout=timeout,check=False)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError('Blender rendering exceeded the time limit') from exc
    if result.returncode:
        raise RuntimeError('Blender render failed: '+result.stderr[-800:])
    paths=sorted(Path(output_dir).glob('frame_*.png'))
    if len(paths)!=frames: raise RuntimeError(f'Expected {frames} rendered frames, got {len(paths)}')
    result_frames=[]
    for path in paths:
        bgr=cv2.imread(str(path),cv2.IMREAD_COLOR)
        if bgr is None: raise RuntimeError('Could not read rendered frame')
        result_frames.append(cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB))
    return result_frames
