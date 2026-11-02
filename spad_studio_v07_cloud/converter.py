"""Convert packed SPAD arrays to displayable PNG, with bounded input sizes."""
import io
import json
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image

MAX_NPY_BYTES = 32 * 1024 * 1024
MAX_ZIP_BYTES = 250 * 1024 * 1024
MAX_FILES = 2000


def decode_npy(data, width, packed=True):
    if len(data) > MAX_NPY_BYTES:
        raise ValueError('NPY exceeds 32 MB limit')
    arr = np.load(io.BytesIO(data), allow_pickle=False)
    if arr.ndim not in (2, 3) or arr.dtype != np.uint8:
        raise ValueError('Expected 2D/3D uint8 SPAD array')
    if packed:
        if not (1 <= width <= arr.shape[1] * 8):
            raise ValueError('Width is incompatible with packed array')
        arr = np.unpackbits(arr, axis=1, bitorder='big')[:, :width, ...]
    elif width != arr.shape[1]:
        raise ValueError('Width does not match unpacked array')
    if not np.isin(arr, [0, 1]).all():
        raise ValueError('Expected binary values (0 and 1)')
    return arr


def to_png(bits, view='RGB channels'):
    if bits.ndim == 3 and view == 'Grayscale (any channel)':
        bits = bits.max(axis=2)
    if bits.ndim == 3 and view == 'Grayscale (mean channels)':
        bits = np.rint(bits.mean(axis=2)).astype(np.uint8)
    image = Image.fromarray((bits * 255).astype(np.uint8))
    buffer = io.BytesIO()
    image.save(buffer, format='PNG')
    return buffer.getvalue()


def get_zip_entries(data):
    if len(data) > MAX_ZIP_BYTES:
        raise ValueError('ZIP exceeds 250 MB limit')
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        entries = [i for i in z.infolist() if i.filename.lower().endswith('.npy') and not i.is_dir()]
        if not entries or len(entries) > MAX_FILES:
            raise ValueError('ZIP must contain 1–2000 NPY frames')
        if any(i.file_size > MAX_NPY_BYTES for i in entries):
            raise ValueError('One or more NPY frames exceed 32 MB')
        if sum(i.file_size for i in entries) > MAX_ZIP_BYTES:
            raise ValueError('Uncompressed NPY data exceeds 250 MB')
        meta = {}
        if 'metadata.json' in z.namelist():
            info = z.getinfo('metadata.json')
            if info.file_size < 100000:
                meta = json.loads(z.read('metadata.json'))
        rgb_width = None
        for name in z.namelist():
            if name.startswith('rgb_reference/') and name.lower().endswith('.png'):
                info = z.getinfo(name)
                if info.file_size <= 20 * 1024 * 1024:
                    with Image.open(io.BytesIO(z.read(name))) as img:
                        rgb_width = img.width
                break
        return entries, meta, rgb_width


def convert_zip(data, width, view, packed=True):
    entries, _, _ = get_zip_entries(data)
    output = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as src, zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as dest:
        for i, info in enumerate(sorted(entries, key=lambda x: x.filename)):
            bits = decode_npy(src.read(info), width, packed)
            dest.writestr(f'spad_png/frame_{i:06d}.png', to_png(bits, view))
    return output.getvalue()


def infer_zip_width(metadata, rgb_width, packed_shape=None):
    """Width is exact only when metadata or an RGB reference provides it."""
    if isinstance(metadata, dict):
        for key in ('image_width', 'width'):
            try:
                value = int(metadata[key])
                if 1 <= value <= 8192:
                    return value, 'metadata.json'
            except (KeyError, ValueError, TypeError):
                pass
    if rgb_width is not None and 1 <= rgb_width <= 8192:
        return rgb_width, 'RGB reference image'
    return None, None
