import tempfile
import math
import numpy as np
from pathlib import Path

import cv2
import streamlit as st
from engine import FACTORS, download_youtube, generate_zip, read_image_zip, read_video, accumulate_from_zip

st.set_page_config(page_title='SPAD Simulation Studio', layout='wide', initial_sidebar_state='collapsed')
from ui_styles import apply_styles, stretch_image
apply_styles()
st.markdown('### SPAD Simulation Studio · v0.8.6')
page = st.radio('Workspace', ['Dataset Generator', 'Virtual Camera Simulation', 'SPAD Data Converter'], horizontal=True, label_visibility='collapsed')
st.divider()
if page == 'Virtual Camera Simulation':
    from virtual_camera_ui import show
    show()
    st.stop()
if page == 'SPAD Data Converter':
    import io
    import zipfile
    from converter import decode_npy, to_png, get_zip_entries, convert_zip, infer_zip_width
    st.header('SPAD Data Converter')
    st.caption('View and export packed binary SPAD NPY files as PNG images.')
    results, properties = st.columns([2, 1], gap='medium')
    results.markdown('#### Conversion preview')
    empty_converter = results.empty()
    empty_converter.info('Select a conversion mode and upload a file in Properties.')
    properties.markdown('#### Properties')
    mode = properties.radio('Conversion mode', ['Single NPY', 'Multiple NPY', 'Dataset ZIP'], horizontal=True)
    view = properties.selectbox('Display', ['RGB channels', 'Grayscale (any channel)', 'Grayscale (mean channels)'])
    packed = properties.checkbox('Input uses np.packbits(axis=1)', value=True)
    width = None
    if mode != 'Dataset ZIP':
        properties.caption('A standalone packed NPY does not reliably contain its original width. Enter it below.')
        width = properties.number_input('Original image width (pixels)', min_value=1, max_value=8192, value=256, step=1)
    if mode == 'Single NPY':
        file = properties.file_uploader('Upload NPY', type=['npy'])
        if file:
            empty_converter.empty()
            try:
                bits = decode_npy(file.getvalue(), int(width), packed)
                png = to_png(bits, view)
                results.image(png, caption=f'{bits.shape[1]} × {bits.shape[0]} SPAD preview')
                results.download_button('Download PNG', png, file_name=Path(file.name).stem + '.png', mime='image/png')
            except Exception as e:
                results.error(str(e))
    elif mode == 'Multiple NPY':
        files = properties.file_uploader('Upload multiple NPY files', type=['npy'], accept_multiple_files=True)
        if files:
            empty_converter.empty()
            if len(files) > 2000:
                results.error('Maximum 2000 files')
            elif properties.button('Convert NPY files'):
                try:
                    out = io.BytesIO()
                    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
                        for i, f in enumerate(files):
                            bits = decode_npy(f.getvalue(), int(width), packed)
                            z.writestr(f'frame_{i:06d}.png', to_png(bits, view))
                    results.download_button('Download PNG ZIP', out.getvalue(), file_name='spad_png_frames.zip', mime='application/zip')
                except Exception as e:
                    results.error(str(e))
    else:
        file = properties.file_uploader('Upload SPAD dataset ZIP', type=['zip'])
        if file:
            empty_converter.empty()
            try:
                entries, meta, rgb_width = get_zip_entries(file.getvalue())
                detected_width, width_source = infer_zip_width(meta, rgb_width)
                if detected_width is not None:
                    results.success(f'Found {len(entries)} NPY frames. Automatically detected width: {detected_width}px ({width_source}).')
                    width = detected_width
                else:
                    results.warning('Width not found in metadata or RGB reference. Please enter it manually.')
                    width = properties.number_input('Original image width (pixels)', min_value=1, max_value=8192, value=256, step=1, key='zip_manual_width')
                if meta:
                    with results.expander('Metadata'):
                        st.json(meta)
                with zipfile.ZipFile(io.BytesIO(file.getvalue())) as z:
                    sample = decode_npy(z.read(entries[0]), int(width), packed)
                results.image(to_png(sample, view), caption='First SPAD frame')
                if properties.button('Convert entire ZIP'):
                    st.session_state.converted_zip = convert_zip(file.getvalue(), int(width), view, packed)
                if st.session_state.get('converted_zip'):
                    results.download_button('Download all PNGs as ZIP', st.session_state.converted_zip, file_name='spad_dataset_png.zip', mime='application/zip')
            except Exception as e:
                results.error(str(e))
    st.stop()
st.header('Dataset Generator')
st.caption('Video / YouTube / rendered RGB → temporal sampling → binary SPAD dataset')
st.info('Research prototype. Built-in Blender scenes are available when Blender is installed on the server. VisionSIM is available in the separate Virtual Camera workspace when configured. Arbitrary .blend uploads are disabled. RIFE requires a separate executable.')

viewport, properties = st.columns([2, 1], gap='medium')
viewport.markdown('#### Dataset preview')
properties.markdown('#### Properties')
with properties:
    with st.expander('Data source', expanded=True):
        source_type = st.radio('1 · Data source', ['Local video (MP4 / MOV / MKV / AVI / WEBM)', 'YouTube URL (authorized videos)', 'Blender / VisionSIM rendered frames ZIP', 'Built-in Blender scene (server rendering)'])
        uploaded = None
        url = None
        authorized = False
        if source_type.startswith('Local'):
            uploaded = st.file_uploader('Upload your video', type=['mp4','mov','mkv','avi','webm'])
        elif source_type.startswith('YouTube'):
            url = st.text_input('YouTube URL', placeholder='https://www.youtube.com/watch?v=...')
            authorized = st.checkbox('I have permission to download and process this video and will comply with YouTube terms.')
            st.caption('Some videos are restricted. Maximum source duration 10 minutes and download size 150 MB.')
        elif source_type.startswith('Blender /'):
            uploaded = st.file_uploader('Upload rendered image sequence ZIP', type=['zip'])
            st.caption('ZIP of existing PNG/JPG frames. Direct .blend upload is not supported.')
        else:
            from blender_backend import SCENES, blender_executable
            scene_name = st.selectbox('Built-in scene', SCENES)
            scene_frames = st.slider('Rendered source frames', 2, 60, 12)
            scene_fps = st.slider('Rendered scene FPS', 1, 120, 30)
            st.caption('Server Blender status: ' + ('available' if blender_executable() else 'not installed; see README.'))
            st.caption('Trusted built-in scenes only. User-uploaded .blend execution is disabled for safety.')

    with st.expander('Video segment', expanded=False):
        st.subheader('2 · Choose video segment')
        start_mode = st.radio('Start position mode', ['Start time (seconds)', 'Start frame (0-based)'], horizontal=True)
        start_value = st.number_input('Start time in seconds' if start_mode.startswith('Start time') else 'Start frame index', min_value=0.0 if start_mode.startswith('Start time') else 0, value=1.0 if start_mode.startswith('Start time') else 30, step=0.5 if start_mode.startswith('Start time') else 1)
        segment_mode = st.radio('Segment length', ['End position', 'Number of source frames'], horizontal=True)
        if segment_mode == 'End position':
            end_value = st.number_input('End time in seconds (exclusive)' if start_mode.startswith('Start time') else 'End frame index (exclusive)', min_value=0.0 if start_mode.startswith('Start time') else 0, value=2.0 if start_mode.startswith('Start time') else 60, step=0.5 if start_mode.startswith('Start time') else 1)
            st.caption('End position is exclusive: the frame at the end index is not included. Maximum 60 source frames per run.')
            max_frames = None
        else:
            max_frames = st.slider('Source frames to process', 2, 60, 5)
            end_value = None

    with st.expander('Temporal sampling', expanded=False):
        factor = st.selectbox('3 · Temporal factor', FACTORS, index=1, format_func=lambda x:f'{x}×')
        method = st.selectbox('Temporal method', ['Repeat (no new motion)', 'Linear blend (not motion GT)', 'Optical flow (CPU, not AI)', 'RIFE neural interpolation (optional GPU)'], index=2)
    with st.expander('Sensor settings', expanded=False):
        ppp = st.number_input('4 · Mean PPP', min_value=.001, max_value=100.0, value=1.0, step=.1)
        flux_mode = st.selectbox('PPP convention', ['Fixed PPP per output frame', 'Fixed photon rate (PPP per source-frame interval)'], index=1)
        dark_ppp = st.number_input('Dark count expectation per output frame (PPP)', min_value=0., max_value=10., value=0., step=.001, format='%.3f')
    with st.expander('Output settings', expanded=False):
        width = st.selectbox('Resize width', [128,256,512], index=1)
        seed = st.number_input('Random seed', min_value=0, max_value=2**32-1, value=42)
        fps_override = st.number_input('Image ZIP FPS (if info.json missing)', min_value=1.0, max_value=1000.0, value=50.0)
    include_rgb = st.checkbox('Include original-time RGB reference frames in ZIP', value=True)
    if max_frames is not None:
        st.info(f'Estimated output: {(max_frames-1)*factor+1:,} frames if {max_frames} input frames are available.')
    else:
        st.info('Output frame count will be calculated from the source FPS and selected start/end positions.')

# Preserve output across slider changes so the preview selector does not erase the result.
if 'result' not in st.session_state:
    st.session_state.result = None

def requested_count(start, fps):
    if preview_only_flag[0]:
        return 2
    if max_frames is not None:
        return max_frames
    end = math.ceil(float(end_value) * fps - 1e-9) if start_mode.startswith('Start time') else int(end_value)
    count = end - start
    if count < 2:
        raise ValueError('End must be at least two source frames after start.')
    if count > 60:
        raise ValueError('Selected segment exceeds 60 source frames. Choose a shorter segment.')
    return count

preview_only_flag = [False]
def load_source(td, preview_only=False):
    preview_only_flag[0] = preview_only
    if source_type.startswith('Built-in'):
        from blender_backend import render_builtin
        frames_to_render = 2 if preview_only else scene_frames
        frames = render_builtin(scene_name, frames_to_render, width, scene_fps, Path(td)/'blender_frames')
        return frames, float(scene_fps), {'type':'blender_builtin','scene':scene_name,'source_frame_count':len(frames),'start_frame':0,'start_time_seconds':0,'end_frame_exclusive':len(frames)}
    if source_type.startswith('YouTube'):
        if not url or not authorized:
            raise ValueError('Enter a YouTube URL and confirm you are authorized to process it.')
        video_path = download_youtube(url, td)
        source = {'type':'youtube', 'url':url}
    elif source_type.startswith('Local'):
        if uploaded is None:
            raise ValueError('Upload a video first.')
        video_path = Path(td)/('input'+Path(uploaded.name).suffix.lower())
        video_path.write_bytes(uploaded.getvalue())
        source = {'type':'local_video', 'filename':uploaded.name}
    else:
        if uploaded is None:
            raise ValueError('Upload an image sequence ZIP first.')
        info_data = uploaded.getvalue()
        # For image sequences, seconds use the FPS stored in info.json if present.
        import io, json, zipfile
        with zipfile.ZipFile(io.BytesIO(info_data)) as z:
            info_names = [n for n in z.namelist() if Path(n).name == 'info.json']
            info = json.loads(z.read(info_names[0])) if info_names else {}
        fps = float(info.get('frame_rate', fps_override)) if isinstance(info, dict) else fps_override
        if not 0 < fps < 100000:
            raise ValueError('Invalid image sequence FPS')
        start = round(float(start_value)*fps) if start_mode.startswith('Start time') else int(start_value)
        frames, info, names = read_image_zip(info_data, requested_count(start, fps), width, start)
        source = {'type':'blender_rendered_frames', 'filename':uploaded.name, 'rgb_files':names, 'has_info_json':bool(info)}
        source.update({'start_frame':start,'start_time_seconds':start/fps, 'end_frame_exclusive':start + len(frames), 'end_time_seconds_exclusive':(start + len(frames))/fps})
        return frames, fps, source
    cap = cv2.VideoCapture(str(video_path))
    fps = cap.get(cv2.CAP_PROP_FPS)
    cap.release()
    if not 0 < fps < 100000:
        raise ValueError('Video FPS missing or invalid')
    start = round(float(start_value)*fps) if start_mode.startswith('Start time') else int(start_value)
    frames, fps = read_video(video_path, requested_count(start, fps), width, start_frame=start)
    source.update({'start_frame':start,'start_time_seconds':start/fps, 'end_frame_exclusive':start + len(frames), 'end_time_seconds_exclusive':(start + len(frames))/fps})
    return frames, fps, source

with viewport:
    preview_clicked = properties.button('Preview selected start frame')
    if preview_clicked:
        try:
            with st.spinner('Reading selected video frame…'), tempfile.TemporaryDirectory() as td:
                frames, fps, source = load_source(td, preview_only=True)
            st.image(frames[0], caption=f"Selected RGB frame {source['start_frame']} at {source['start_time_seconds']:.3f} s · {fps:.2f} FPS", width=512)
        except Exception as exc:
            st.error(f'Preview failed: {exc}')

    generate_clicked = properties.button('Generate SPAD dataset', type='primary')
    if generate_clicked:
        st.session_state.result = None
        try:
            with st.spinner('Loading frames and simulating SPAD…'), tempfile.TemporaryDirectory() as td:
                frames, fps, source = load_source(td)
                progress = st.progress(0, text='Simulating photons…')
                def cb(done, total):
                    progress.progress(min(done/total, 1.0), text=f'SPAD frames {done}/{total}')
                blob, meta, previews = generate_zip(frames, fps, factor, method, ppp, flux_mode, int(seed), source, include_rgb, dark_ppp, td, cb)
            st.session_state.result = (blob, meta, previews)
        except Exception as exc:
            st.error(f'Generation failed: {exc}')

    if st.session_state.result is None and not preview_clicked and not generate_clicked:
        st.markdown('''<div class="studio-empty"><strong>Dataset viewport</strong><p>Select a source in Properties, then preview or generate a dataset.</p><div class="studio-preview-grid"><span>Original RGB</span><span>Binary SPAD</span><span>Accumulation</span><span>Dataset information</span></div></div>''', unsafe_allow_html=True)

    if st.session_state.result is not None:
        blob, meta, previews = st.session_state.result
        st.success(f"Generated {meta['output_frame_count']:,} SPAD frames at {meta['target_fps']:,.2f} FPS ({meta['time_step_us']:,.2f} μs apart)")
        st.subheader('5 · Inspect generated frames')
        choices = list(range(len(previews)))
        idx = st.select_slider('Preview position (sampled from output sequence)', options=choices, value=choices[len(choices)//2], format_func=lambda i: f"Frame {previews[i][0]} · {previews[i][0]/meta['target_fps']:.3f}s from start")
        k, rgb, spad = previews[idx]
        left, right = st.columns(2)
        stretch_image(left, rgb, caption=f'RGB frame at output index {k}')
        stretch_image(right, spad, caption=f'Binary SPAD frame at output index {k}')
        st.caption(f"Preview shows {len(previews)} sampled frames. The downloadable ZIP contains all {meta['output_frame_count']} SPAD frames, not just these previews.")
        st.subheader('6 · SPAD Accumulation Preview')
        available = meta['output_frame_count']
        window_options = [n for n in (1, 2, 4, 8, 16, 32) if n <= available]
        count = st.select_slider('Consecutive SPAD frames to accumulate', options=window_options, value=window_options[min(3, len(window_options)-1)])
        first = st.slider('First SPAD frame of accumulation window', 0, available-count, min(k, available-count))
        display_mode = st.radio('Display', ['Counts (fixed 0–32 scale)', 'Average (0–1 scale)'], horizontal=True)
        try:
            width_px = rgb.shape[1]
            accumulated = accumulate_from_zip(blob, first, count, width_px)
            display = accumulated.astype(np.float32) / count
            if display_mode.startswith('Counts'):
                image = np.clip(accumulated.astype(np.float32) / 32 * 255, 0, 255).astype(np.uint8)
            else:
                image = np.clip(display * 255, 0, 255).astype(np.uint8)
            st.image(image, caption=f'Accumulation of SPAD frames {first}–{first+count-1} (raw max count {int(accumulated.max())})', width=512)
            st.caption('Counts uses a fixed 0–32 display scale for comparisons; Average uses 0–1. Accumulating moving subjects may cause blur.')
            st.write(f'Mean raw detections per channel-pixel: {float(accumulated.mean()):.3f} | Maximum: {int(accumulated.max())}')
        except Exception as exc:
            st.error(f'Accumulation preview failed: {exc}')
        st.download_button('Download SPAD dataset ZIP', data=blob, file_name='spad_dataset_v07.zip', mime='application/zip')
        with st.expander('Experiment metadata'):
            st.json(meta)

st.divider()
st.markdown('**Available:** local videos, authorized YouTube retrieval, rendered image ZIP, temporal sampling, Bernoulli SPAD simulation, ZIP export, start/end position, sampled preview selection and photon accumulation. **Not supported in this workspace:** VisionSIM scene rendering, user-uploaded .blend execution, full per-frame browser playback, calibrated sensor model. RIFE requires a separate executable.')
