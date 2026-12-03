"""Local VisionSIM CLI bridge; no uploaded Blender scripts or scenes."""
import os, shutil, subprocess, json, io, zipfile, time
from command_monitor import run_command
from pathlib import Path
import numpy as np
from PIL import Image
from blender_backend import blender_executable, SCENES

ROOT = Path(__file__).resolve().parent

def visionsim_executable():
    configured = os.environ.get('VISIONSIM_EXECUTABLE')
    if configured:
        return shutil.which(configured) or (configured if Path(configured).is_file() else None)
    for p in (ROOT/'.venv-visionsim/Scripts/visionsim.exe', ROOT/'.venv-visionsim/bin/visionsim'):
        if p.is_file(): return str(p)
    return shutil.which('visionsim')

def run(cmd, cwd, env=None, progress=None, log_sink=None):
    return run_command(cmd, cwd=cwd, env=env, progress=progress, log_sink=log_sink)

def diagnose_blender(blender, cwd):
    script = """
import sys
import importlib.util
import bpy

print("Blender version:", bpy.app.version_string)
print("Python version:", sys.version)
print("Python executable:", sys.executable)
print("Python paths:", sys.path)

for name in ["visionsim", "rpyc", "peewee", "torch", "numpy", "scipy"]:
    try:
        spec = importlib.util.find_spec(name)
        print(name, ":", spec.origin if spec else "MISSING")
    except Exception as e:
        print(name, ":", str(e))
"""

    result = subprocess.run(
        [blender, '--background', '--factory-startup',
         '--python-expr', script],
        cwd=cwd,
        capture_output=True,
        text=True,
        errors='replace',
        timeout=60
    )

    return result.stdout + '\n' + result.stderr

def decode_frame(folder, entry, width):
    path = folder / entry['file_path']
    arr = np.load(path, mmap_mode='r', allow_pickle=False)
    if arr.ndim != 4 or arr.dtype != np.uint8 or entry['bitpack_dim'] != 2:
        raise ValueError('Unexpected VisionSIM packed array format')
    if arr.shape[2] != (width+7)//8:
        raise ValueError('Packed width mismatch')
    return np.unpackbits(arr[int(entry['offset'])], axis=1, count=width, bitorder='big')

def simulate(workdir, scene, frames, fps, width, motion, distance, rotation, light, factor, seed, depth, flow, progress=None, log_sink=None):
    started = time.monotonic()
    timings = {}
    stage = None
    stage_start = started
    def report(log=""):
        if progress: progress(stage, dict(timings), time.monotonic()-stage_start, time.monotonic()-started, log)
    def begin(name):
        nonlocal stage, stage_start
        if stage is not None: timings[stage] = round(time.monotonic()-stage_start, 3)
        stage = name
        stage_start = time.monotonic()
        if log_sink: log_sink("STAGE: " + name)
        report()
    workdir = Path(workdir).resolve()
    blender, vs = blender_executable(), visionsim_executable()
    if not blender or not vs: raise RuntimeError('Blender and VisionSIM must be installed locally.')
    if scene not in SCENES or motion not in ('Static','Linear','Orbit') or not 2<=frames<=120 or width not in (128,256,512) or not 1<=fps<=1000 or not .01<=factor<=5:
        raise ValueError('Invalid simulation settings')
    blend=workdir/'scene.blend'; output=workdir/'dataset'
    begin("Create Blender scene")
    run([blender,'--background','--factory-startup','--python-exit-code','1','--python',ROOT/'virtual_camera_scene.py','--','--scene',scene,'--output',blend,'--frames',frames,'--width',width,'--fps',fps,'--motion',motion,'--distance',distance,'--rotation',rotation,'--light',light],workdir,progress=report, log_sink=log_sink)
    cmd=[vs,'blender.render-animation',blend,output,'--frame-start','1','--frame-end',frames,'--config.width',width,'--config.height',width,'--config.no-autoexec']
    if depth: cmd.append('--config.include-depths')
    if flow: cmd.append('--config.include-flows')

    begin("Check cloud dependencies")
    cloud_env = None
    diagnostic_executable = blender

    if os.name == 'posix' and Path('/usr/bin/python3.13').exists():
        from cloud_setup import (
            setup_blender_dependencies,
            create_blender_wrapper
        )

        cloud_env = setup_blender_dependencies(progress=report, log_sink=log_sink)
        wrapper = create_blender_wrapper(blender)
        diagnostic_executable = wrapper

        cmd.extend([
            '--config.executable',
            wrapper
        ])

    begin("VisionSIM startup and ground truth rendering")
    try:
        run(cmd, workdir, env=cloud_env, progress=report, log_sink=log_sink)
    except (RuntimeError, TimeoutError) as e:
        if log_sink: log_sink(str(e))
        try:
            diagnostics = diagnose_blender(diagnostic_executable, workdir)
        except Exception as diagnostic_error:
            diagnostics = str(diagnostic_error)
        if log_sink: log_sink(diagnostics)
        if log_sink:
            for path in (workdir / "logs").rglob("*"):
                if path.is_file() and path.suffix.lower() in (".log", ".txt", ""):
                    try: log_sink("CHILD LOG: " + str(path.name) + "\n" + path.read_text(errors="replace"))
                    except OSError: pass
        raise RuntimeError(
            'BLENDER DIAGNOSTICS:\n'
            + diagnostics
            + '\nVISIONSIM ERROR:\n'
            + str(e)
        ) from e

    begin('Generate SPAD frames')
    spad=output/'spad'
    run([vs,'emulate.spad','--input-dir',output/'frames','--output-dir',spad,'--factor',factor,'--seed',seed],workdir,progress=report, log_sink=log_sink)
    begin('Validate and decode outputs')
    meta=json.loads((spad/'transforms.json').read_text())
    entries=meta['frames']; rgb_paths=sorted((output/'frames').rglob('*.png'))
    if len(entries)!=frames or len(rgb_paths)!=frames or abs(float(meta['fps'])-fps)>1e-6 or int(meta['w'])!=width or int(meta['h'])!=width:
        raise ValueError('Rendered frame count, resolution or FPS mismatch')
    if depth and not list((output/'depths').rglob('*.exr')): raise ValueError('Depth output missing')
    if flow and not list((output/'flows').rglob('*.exr')): raise ValueError('Flow output missing')
    bits=np.stack([decode_frame(spad,e,width) for e in entries])
    if bits.shape!=(frames,width,width,3): raise ValueError('Unexpected decoded shape')
    rgb=[np.array(Image.open(p).convert('RGB')) for p in rgb_paths]
    settings=dict(scene=scene,frames=frames,fps=fps,width=width,motion=motion,distance=distance,rotation=rotation,light=light,visionsim_factor=factor,seed=seed,depth=depth,flow=flow,temporal_method='direct Blender rendering',bitorder_assumption='big')
    begin('Package dataset')
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
        for p in output.rglob('*'):
            if p.is_file(): z.write(p,p.relative_to(output).as_posix())
        z.write(blend,'scene.blend')
        z.writestr('studio_settings.json',json.dumps(settings,indent=2))
    begin('Complete')
    performance = {'stage_seconds': timings, 'total_seconds_before_report': round(time.monotonic()-started, 3)}
    with zipfile.ZipFile(buf, 'a', zipfile.ZIP_DEFLATED) as z:
        z.writestr('performance.json', json.dumps(performance, indent=2))
    settings['performance'] = performance
    return buf.getvalue(),meta,rgb,bits,settings
