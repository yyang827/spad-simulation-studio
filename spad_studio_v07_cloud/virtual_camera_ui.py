import tempfile
import io
import zipfile
from pathlib import PurePosixPath
from PIL import Image
import numpy as np
import streamlit as st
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
    st.title('Virtual Camera Simulation · v0.8.2')
    st.caption('Direct Blender rendering →VisionSIM binary SPAD. No image interpolation.')
    ready=bool(blender_executable() and visionsim_executable())
    st.write('Blender:', 'available' if blender_executable() else 'missing', '| VisionSIM:', 'available' if visionsim_executable() else 'missing')
    st.info('Local research prototype. VisionSIM factor is not calibrated PPP. Only trusted built-in scenes are supported.')
    with st.form('virtual_settings'):
        scene=st.selectbox('Scene',SCENES)
        fps=st.selectbox('Direct render FPS',[24,60,120,240,400,1000],index=2)
        frames=st.slider('Frames',2,120,12)
        width=st.selectbox('Square resolution',[128,256,512],index=1)
        motion=st.selectbox('Camera motion',['Static','Linear','Orbit'],index=1)
        distance=st.slider('Camera travel (Blender units; orbit arc length)',0.,3.,.5)
        rotation=st.slider('Object motion angle (degrees)',0,360,30)
        light=st.slider('Area light energy',100,1500,650)
        factor=st.number_input('VisionSIM factor',.01,5.,1.,.05)
        seed=st.number_input('Seed',0,2147483647,42)
        depth=st.checkbox('Depth EXR',True); flow=st.checkbox('Optical flow EXR',True)
        go=st.form_submit_button('Render and simulate',disabled=not ready)
    if go:
        st.session_state.pop('virtual_result',None)
        status = st.status('Starting simulation', expanded=True)
        stage_box = status.empty()
        timing_box = status.empty()
        log_box = status.empty()
        current = ['Starting simulation']
        def progress(stage, timings, elapsed, total, log):
            current[0] = stage
            status.update(label=f'{stage} | {total:.1f}s elapsed')
            stage_box.write(f'Current stage: {elapsed:.1f}s')
            timing_box.markdown('  \n'.join(f'Completed: {k} — {v:.2f}s' for k,v in timings.items()))
            log_box.code(log[-12000:] or 'Waiting for output...', language='text')
        try:
            with tempfile.TemporaryDirectory() as td:
                st.session_state.virtual_result=simulate(td,scene,frames,fps,width,motion,distance,rotation,light,factor,int(seed),depth,flow,progress=progress)
            status.update(label='Simulation complete', state='complete', expanded=False)
        except Exception as exc:
            status.update(label='Failed: '+current[0], state='error', expanded=True)
            st.error(str(exc))
    if 'virtual_result' not in st.session_state: return
    blob,meta,rgb,bits,settings=st.session_state.virtual_result
    n=len(bits)
    st.success(f'{n} frames at {meta["fps"]} FPS; first-to-last duration {(n-1)/meta["fps"]:.4f} s')
    i=st.slider('Frame index',0,n-1,0)
    a,b=st.columns(2); a.image(rgb[i],caption='Rendered RGB'); b.image(bits[i]*255,caption='Binary SPAD')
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
