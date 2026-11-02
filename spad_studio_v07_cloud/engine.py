"""Small, reproducible RGB-to-binary-SPAD research prototype."""
import io
import json
import math
import os
import re
import subprocess
import tempfile
import zipfile
from pathlib import Path
from urllib.parse import urlparse

import cv2
import numpy as np
from PIL import Image

FACTORS = (1, 8, 32, 64, 128, 256, 326)
VIDEO_EXTENSIONS = {'.mp4', '.mov', '.mkv', '.avi', '.webm'}
IMAGE_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.bmp', '.tif', '.tiff'}


def srgb_to_linear(rgb):
    v = rgb.astype(np.float32) / 255.0
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


def resize_rgb(rgb, width):
    h, w = rgb.shape[:2]
    nw = min(w, int(width))
    nh = max(1, round(h * nw / w))
    return cv2.resize(rgb, (nw, nh), interpolation=cv2.INTER_AREA) if nw != w else rgb


def read_video(path, max_frames, width, start_frame=0):
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise ValueError('Could not open video; check codec or convert to MP4 (H.264).')
    fps = cap.get(cv2.CAP_PROP_FPS)
    if not np.isfinite(fps) or fps <= 0:
        cap.release()
        raise ValueError('Video FPS missing; provide a file with valid FPS metadata.')
    if start_frame < 0:
        cap.release()
        raise ValueError("Start frame must be nonnegative")
    if start_frame:
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(start_frame))
    frames = []
    try:
        for _ in range(max_frames):
            ok, bgr = cap.read()
            if not ok:
                break
            frames.append(resize_rgb(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), width))
    finally:
        cap.release()
    if len(frames) < 2:
        raise ValueError('Need at least two readable frames at the selected start position. Choose an earlier start.')
    return frames, float(fps)


def read_image_zip(data, max_frames, width, start_frame=0):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = sorted((n for n in z.namelist() if Path(n).suffix.lower() in IMAGE_EXTENSIONS and not n.startswith('__MACOSX/') and not Path(n).name.startswith('.')))
        if len(names) < start_frame + 2:
            raise ValueError('ZIP does not contain two frames after the selected start position.')
        frames = []
        for name in names[start_frame:start_frame + max_frames]:
            if z.getinfo(name).file_size > 60 * 1024 * 1024:
                raise ValueError('Individual image too large (60 MB limit).')
            with Image.open(io.BytesIO(z.read(name))) as img:
                frames.append(resize_rgb(np.array(img.convert('RGB')), width))
        metadata = {}
        for name in z.namelist():
            if Path(name).name == 'info.json':
                try:
                    metadata = json.loads(z.read(name))
                except (ValueError, KeyError):
                    pass
                break
    return frames, metadata, names[start_frame:start_frame + max_frames]


def is_youtube_url(url):
    parsed = urlparse(url.strip())
    host = (parsed.hostname or '').lower()
    return parsed.scheme == 'https' and (host == 'youtu.be' or host == 'youtube.com' or host.endswith('.youtube.com'))


def download_youtube(url, workdir, max_mb=150):
    if not is_youtube_url(url):
        raise ValueError('Only HTTPS youtube.com / youtu.be links are accepted.')
    try:
        import yt_dlp
    except ImportError as exc:
        raise RuntimeError('yt-dlp is not installed; run pip install -r requirements.txt') from exc
    output = str(Path(workdir) / 'youtube.%(ext)s')
    opts = {
        'format': 'bestvideo[height<=720][ext=mp4]/bestvideo[height<=720]/bestvideo[ext=mp4]/bestvideo/best',
        'outtmpl': output,
        'noplaylist': True,
        'quiet': True,
        'no_warnings': True,
        'max_filesize': max_mb * 1024 * 1024,
        'match_filter': yt_dlp.utils.match_filter_func('duration <= 600'),
        'restrictfilenames': True,
        'cachedir': False,
    }
    with yt_dlp.YoutubeDL(opts) as dl:
        dl.download([url])
    candidates = [p for p in Path(workdir).glob('youtube.*') if p.suffix.lower() in VIDEO_EXTENSIONS]
    if not candidates:
        raise RuntimeError('Video unavailable, not downloadable, or blocked by the size/duration limits.')
    path = candidates[0]
    if path.stat().st_size > max_mb * 1024 * 1024:
        raise RuntimeError('Downloaded file exceeds the size limit.')
    return path


def interpolate_linear(frames, factor):
    for k in range((len(frames) - 1) * factor + 1):
        i, j = divmod(k, factor)
        if i >= len(frames) - 1:
            yield frames[-1]
        elif j == 0:
            yield frames[i]
        else:
            a = j / factor
            yield np.clip((1 - a) * frames[i].astype(np.float32) + a * frames[i + 1].astype(np.float32), 0, 255).astype(np.uint8)


def interpolate_repeat(frames, factor):
    for k in range((len(frames) - 1) * factor + 1):
        yield frames[min(k // factor, len(frames) - 1)]


def interpolate_optical_flow(frames, factor):
    """OpenCV Farneback optical flow; not AI and not physically correct ground truth."""
    yield frames[0]
    for a, b in zip(frames, frames[1:]):
        ga = cv2.cvtColor(a, cv2.COLOR_RGB2GRAY)
        gb = cv2.cvtColor(b, cv2.COLOR_RGB2GRAY)
        flow_ab = cv2.calcOpticalFlowFarneback(ga, gb, None, .5, 3, 15, 3, 5, 1.2, 0)
        flow_ba = cv2.calcOpticalFlowFarneback(gb, ga, None, .5, 3, 15, 3, 5, 1.2, 0)
        h, w = ga.shape
        xx, yy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
        for j in range(1, factor):
            t = j / factor
            wa = cv2.remap(a, xx - t * flow_ab[..., 0], yy - t * flow_ab[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            wb = cv2.remap(b, xx - (1-t) * flow_ba[..., 0], yy - (1-t) * flow_ba[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            yield np.clip((1-t)*wa.astype(np.float32) + t*wb.astype(np.float32), 0, 255).astype(np.uint8)
        yield b


def interpolate_rife(frames, factor, workdir):
    """Optional real neural RIFE via configured rife-ncnn-vulkan CLI.

    The CLI supports -i input frames dir, -o output frames dir, -n total frames.
    Executable path is configured server-side, not taken from an untrusted user.
    """
    exe = os.environ.get('RIFE_EXECUTABLE', '').strip()
    if not exe or not Path(exe).is_file():
        raise RuntimeError('RIFE_EXECUTABLE not configured. Install rife-ncnn-vulkan and set the executable path, or use Optical flow.')
    inp = Path(workdir) / 'rife_in'
    out = Path(workdir) / 'rife_out'
    inp.mkdir()
    out.mkdir()
    for i, frame in enumerate(frames):
        Image.fromarray(frame).save(inp / f'{i:08d}.png')
    n = (len(frames) - 1) * factor + 1
    cmd = [exe, '-i', str(inp), '-o', str(out), '-n', str(n)]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=1200, check=False)
    if result.returncode != 0:
        raise RuntimeError(f'RIFE failed: {result.stderr[-800:]}')
    output_files = sorted(out.glob('*.png'))
    if len(output_files) != n:
        raise RuntimeError(f'RIFE returned {len(output_files)} frames, expected {n}. Check your executable version.')
    for path in output_files:
        with Image.open(path) as img:
            yield np.array(img.convert('RGB'))


def generate_zip(frames, fps, factor, method, ppp, flux_mode, seed, source, include_rgb=True, dark_ppp=0, workdir=None, frame_callback=None, preview_count=12):
    if len(frames) < 2:
        raise ValueError('Need two or more frames')
    n = (len(frames)-1)*factor + 1
    target_fps = fps * factor
    if method == 'Repeat (no new motion)':
        it = interpolate_repeat(frames, factor)
    elif method == 'Linear blend (not motion GT)':
        it = interpolate_linear(frames, factor)
    elif method == 'Optical flow (CPU, not AI)':
        it = interpolate_optical_flow(frames, factor)
    elif method == 'RIFE neural interpolation (optional GPU)':
        if workdir is None:
            raise ValueError('RIFE requires a working directory')
        it = interpolate_rife(frames, factor, workdir)
    else:
        raise ValueError('Unknown temporal method')
    metadata = {
        'version': '0.7', 'source': source, 'source_fps': fps,
        'image_width': int(frames[0].shape[1]), 'image_height': int(frames[0].shape[0]),
        'target_fps': target_fps, 'temporal_factor': factor,
        'temporal_method': method, 'source_frame_count': len(frames),
        'output_frame_count': n, 'time_step_us': 1e6 / target_fps,
        'input_ppp': ppp, 'flux_mode': flux_mode,
        'effective_ppp_per_output_frame': ppp if flux_mode == 'Fixed PPP per output frame' else ppp / factor,
        'dark_ppp_per_output_frame': dark_ppp,
        'sensor_model': 'idealized independent Poisson-to-Bernoulli RGB channel detection',
        'rgb_linearization': 'IEC sRGB inverse transfer curve (approximation to radiance)',
        'random_seed': seed, 'packed_format': 'numpy packbits(axis=1), shape (H, ceil(W/8), 3), bitorder big',
        'warnings': [
            'Temporal interpolation does not create measured high-speed motion ground truth.',
            'PPP is calibrated relative to mean linearized RGB intensity; not absolute radiometry.',
            'RGB channels are independent virtual detectors, not a physical CFA sensor.',
            'No PDE, dead time, afterpulsing, or calibrated dark-count model.',
            'Input RGB may be tone-mapped; sRGB linearization is only an approximation.'
        ],
    }
    rng = np.random.default_rng(int(seed))
    out = io.BytesIO()
    previews = []
    preview_indices = set(np.linspace(0, n-1, min(preview_count, n), dtype=int).tolist())
    effective_ppp = metadata['effective_ppp_per_output_frame']
    with zipfile.ZipFile(out, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=3) as z:
        z.writestr('metadata.json', json.dumps(metadata, indent=2, ensure_ascii=False))
        for k, rgb in enumerate(it):
            if k >= n:
                break
            linear = srgb_to_linear(rgb)
            # Normalize mean scene intensity to the selected mean PPP.
            mean_l = max(float(linear.mean()), 1e-8)
            expected = effective_ppp * (linear / mean_l) + dark_ppp
            p = -np.expm1(-expected)
            bits = (rng.random(p.shape) < p).astype(np.uint8)
            packed = np.packbits(bits, axis=1)
            b = io.BytesIO()
            np.save(b, packed, allow_pickle=False)
            z.writestr(f'spad_packed/frame_{k:06d}.npy', b.getvalue())
            if include_rgb and (k % factor == 0 or k == n-1):
                b = io.BytesIO()
                Image.fromarray(rgb).save(b, format='PNG')
                z.writestr(f'rgb_reference/frame_{k:06d}.png', b.getvalue())
            if k in preview_indices:
                previews.append((k, rgb.copy(), bits * 255))
            if frame_callback and (k % max(1, n//100) == 0 or k == n-1):
                frame_callback(k+1, n)
    out.seek(0)
    return out.getvalue(), metadata, previews


def accumulate_from_zip(blob, index, count, width):
    """Sum actual packed binary SPAD frames; not sampled browser previews."""
    if count < 1 or index < 0:
        raise ValueError('Invalid accumulation window')
    total = None
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        for k in range(index, index + count):
            name = f'spad_packed/frame_{k:06d}.npy'
            packed = np.load(io.BytesIO(z.read(name)), allow_pickle=False)
            bits = np.unpackbits(packed, axis=1, count=width)
            if total is None:
                total = np.zeros(bits.shape, dtype=np.uint32)
            total += bits
    return total
