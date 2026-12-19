import tempfile
import time
import os
import traceback
from pathlib import Path
try:
    import psutil
except ImportError:
    psutil = None
import io
import zipfile
from pathlib import PurePosixPath
from PIL import Image
import numpy as np
import streamlit as st
from camera_preview import mount, completed_rgb
from ui_styles import stretch_image
from blender_backend import SCENES, blender_executable
from visionsim_backend import visionsim_executable, simulate

def preview_index(blob, kind):
    """Index native VisionSIM PNG previews by their exact frame number."""
    prefix = 'previews/depths/' if kind == 'depth' else 'previews/flows/forward/'
    result = {}
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        for name in z.namelist():
            p = PurePosixPath(name)
            if name.startswith(prefix) and p.suffix.lower() == '.png' and p.stem.isdigit():
                frame = int(p.stem)
                if frame in result:
                    raise ValueError('Ambiguous preview frame: ' + str(frame))
                result[frame] = name
    return result


def show_preview(column, blob, kind, frame, enabled):
    label = 'Ground Truth Depth' if kind == 'depth' else 'Ground Truth Flow (forward)'
    column.markdown('**' + label + '**')
    if not enabled:
        column.caption('Not requested for this run.')
        return
    try:
        index = preview_index(blob, kind)
        if frame not in index:
            column.caption('No native PNG preview for this frame. Check the exported EXR files.')
            return
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            with Image.open(io.BytesIO(z.read(index[frame]))) as im:
                column.image(im.convert('RGB'), caption=f'VisionSIM preview · frame {frame}')
    except (ValueError, OSError, zipfile.BadZipFile, KeyError) as exc:
        column.warning(f'Preview unavailable: {exc}')


def show():
    st.header('Virtual Camera Simulation')
    st.caption('Direct Blender rendering →VisionSIM binary SPAD. No image interpolation.')
    ready=bool(blender_executable() and visionsim_executable())
    st.write('Blender:', 'available' if blender_executable() else 'missing', '| VisionSIM:', 'available' if visionsim_executable() else 'missing')
    st.info('Local research prototype. VisionSIM factor is not calibrated PPP. Only trusted built-in scenes are supported.')
    viewport, properties = st.columns([2, 1], gap='medium')
    with viewport:
        st.markdown('#### Camera viewport')
        preview_slot = st.empty()
    with properties:
        st.markdown('#### Properties')
        scene=st.selectbox('Scene', SCENES)
        with st.form('virtual_settings'):
            with st.expander('Scene & motion', expanded=True):
                motion=st.selectbox('Camera motion',['Static','Linear','Orbit'],index=1)
                distance=st.slider('Camera travel (Blender units; orbit arc length)',0.,3.,.5)
                rotation=st.slider('Object motion angle (degrees)',0,360,30)
            with st.expander('Capture settings', expanded=True):
                fps=st.selectbox('Direct render FPS',[24,60,120,240,400,1000],index=2)
                frames=st.slider('Frames',2,120,12)
                width=st.selectbox('Square resolution',[128,256,512],index=1)
            with st.expander('Sensor settings', expanded=True):
                light=st.slider('Area light energy',100,1500,650)
                factor=st.number_input('VisionSIM factor',.01,5.,1.,.05)
                seed=st.number_input('Seed',0,2147483647,42)
            with st.expander('Dataset outputs', expanded=True):
                depth=st.checkbox('Depth EXR',True); flow=st.checkbox('Optical flow EXR',True)
                go=st.form_submit_button('Render and simulate',disabled=not ready)
    if go or 'virtual_result' not in st.session_state or st.session_state.virtual_result[-1]['scene'] != scene:
        update = mount(preview_slot, scene, frames)
    if go:
        st.session_state.pop('virtual_result',None)
        st.subheader('Simulation progress')
        status = st.empty()
        stage_box = st.empty()
        timing_box = st.empty()
        resource_box = st.empty()
        log_box = st.empty()
        stages = (
            'Create Blender scene', 'Check cloud dependencies',
            'VisionSIM startup and ground truth rendering',
            'Generate SPAD frames', 'Validate and decode outputs',
            'Package dataset',
        )
        latest_timings = {}
        def show_stages(stage, timings, elapsed=0, failed=False):
            rows = []
            for name in stages:
                if name in timings:
                    rows.append(f'✓ **Completed:** {name} — {timings[name]:.2f}s')
                elif name == stage:
                    label = 'Failed' if failed else 'Running'
                    rows.append(f'**{label}: {name} — {elapsed:.1f}s**')
                else:
                    rows.append(f'○ Pending: {name}')
            timing_box.markdown('  \n'.join(rows))
        status.info('Starting simulation')
        show_stages(None, {})
        current = ['Starting simulation']
        last_scan = [0.0]
        last_count = [-1]
        last_update = [0.0]
        last_total = [0.0]
        with tempfile.TemporaryDirectory() as td:
            log_path = Path(td) / 'simulation.log'
            with log_path.open('w', encoding='utf-8') as log_file:
                def sink(line):
                    log_file.write(time.strftime('%H:%M:%S') + ' ' + str(line) + '\n')
                    log_file.flush()
                def progress(stage, timings, elapsed, total, log):
                    changed = current[0] != stage
                    current[0] = stage
                    last_total[0] = total
                    now = time.monotonic()
                    if stage == stages[2]:
                        if changed or now - last_scan[0] >= .2:
                            last_scan[0] = now
                            count = completed_rgb(Path(td) / 'dataset' / 'frames')
                            if count > last_count[0]:
                                update('Blender · RGB rendering', count)
                                last_count[0] = count
                    elif changed:
                        label = {stages[3]: 'SPAD simulation', 'Complete': 'Finalizing dataset'}
                        update(label.get(stage, stage))
                    if not changed and time.monotonic()-last_update[0] < 1:
                        return
                    last_update[0] = time.monotonic()
                    latest_timings.update(timings)
                    status.info(f'{stage} | {total:.1f}s elapsed')
                    stage_box.write(f'Current stage: {elapsed:.1f}s')
                    show_stages(stage, timings, elapsed)
                    if psutil:
                        try:
                            root = psutil.Process(os.getpid())
                            processes = [root] + root.children(recursive=True)
                            rss = sum(p.memory_info().rss for p in processes if p.is_running())
                            resource_box.caption(f'Process-tree RSS: {rss/1024**2:.0f} MiB (shared pages may be counted twice) | System CPU: {psutil.cpu_percent():.0f}% (not app quota)')
                        except (psutil.Error, OSError): pass
                    log_box.code(log[-12000:] or 'No new subprocess output.', language='text')
                try:
                    st.session_state.virtual_result=simulate(td,scene,frames,fps,width,motion,distance,rotation,light,factor,int(seed),depth,flow,progress=progress,log_sink=sink)
                    update('Dataset ready', frames, 'complete')
                    time.sleep(1.2)
                    status.success('Simulation complete')
                    show_stages('Complete', latest_timings)
                    stage_box.write(f'Total elapsed: {last_total[0]:.2f}s')
                    log_box.empty()
                    sink('Simulation complete')
                except Exception as exc:
                    update('Failed · ' + current[0], state='failed')
                    viewport.error(str(exc)[-4000:])
                    sink(traceback.format_exc())
                    status.error('Failed: '+current[0])
                    show_stages(current[0], latest_timings, failed=True)
            st.session_state.virtual_logs = log_path.read_text(encoding='utf-8')
    if 'virtual_logs' in st.session_state:
        logs = st.session_state.virtual_logs
        st.download_button('Download full simulation logs', logs, 'simulation.log.txt', 'text/plain')
        with st.expander('Full logs (select and copy)'):
            st.code(logs, language='text')
        st.caption('Full logs are available after completion or failure. Logs may contain local paths; review before sharing.')
    if 'virtual_result' not in st.session_state:
        return
    blob,meta,rgb,bits,settings=st.session_state.virtual_result
    n=len(bits)
    results = preview_slot if settings['scene'] == scene else viewport
    with results.container():
        st.caption('Simulation results · ' + settings['scene'])
        st.success(f'{n} frames at {meta["fps"]} FPS; first-to-last duration {(n-1)/meta["fps"]:.4f} s')
        i=st.slider('Frame index',0,n-1,0)
        a,b=st.columns(2); stretch_image(a, rgb[i], caption='Rendered RGB'); stretch_image(b, bits[i]*255, caption='Binary SPAD')
        c,d=st.columns(2)
        show_preview(c,blob,'depth',i+1,settings.get('depth',False))
        show_preview(d,blob,'flow',i+1,settings.get('flow',False))
        st.caption('Depth and flow colors are native VisionSIM visualizations, not raw numerical values. Original EXR files remain in the ZIP.')
        count=st.slider('Accumulation length',1,n,min(8,n)); start=st.slider('Accumulation start',0,n-count,0) if count<n else 0
        st.image((bits[start:start+count].mean(axis=0)*255).astype(np.uint8),caption='Mean SPAD accumulation')
        st.write(f'Mean detection fraction: {bits.mean():.4f}')
    with st.expander('Camera pose and intrinsics'): st.json(meta)
    with st.expander('Run settings'): st.json(settings)
    with st.expander('Performance summary', expanded=True):
        st.json(settings.get('performance', {}))
    st.download_button('Download native VisionSIM dataset ZIP',blob,'visionsim_dataset.zip','application/zip')
    st.caption('Native multi-frame NPY files are not compatible with the legacy single-frame converter. Original depth and flow EXR files are preserved.')
