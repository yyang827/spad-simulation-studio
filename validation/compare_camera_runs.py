"""Compare scientific payloads of two native camera ZIPs with identical inputs."""
import argparse
import io
import json
import zipfile

import numpy as np
from PIL import Image


def compare(before, after):
    # Blender files, SQLite containers and performance logs can vary by run.
    with zipfile.ZipFile(before) as a, zipfile.ZipFile(after) as b:
        if sorted(a.namelist()) != sorted(b.namelist()):
            raise ValueError('ZIP manifests differ')
        for name in ('studio_settings.json', 'spad/transforms.json'):
            if json.loads(a.read(name)) != json.loads(b.read(name)):
                raise ValueError(f'{name} differs')
        frames = json.loads(a.read('studio_settings.json'))['frames']
        rgb = [n for n in a.namelist() if n.startswith('frames/') and n.endswith('.png')]
        spad = [n for n in a.namelist() if n.startswith('spad/') and n.endswith('.npy')]
        if len(rgb) != frames or not spad:
            raise ValueError('Missing RGB or SPAD frames')
        for name in rgb:
            with Image.open(io.BytesIO(a.read(name))) as x, Image.open(io.BytesIO(b.read(name))) as y:
                np.testing.assert_array_equal(np.asarray(x), np.asarray(y), err_msg=name)
        for name in spad:
            x, y = (np.load(io.BytesIO(z.read(name)), allow_pickle=False) for z in (a, b))
            np.testing.assert_array_equal(x, y, err_msg=name)
        print(f'Matched settings, transforms, {frames} RGB frames and {len(spad)} packed SPAD arrays')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before')
    parser.add_argument('after')
    args = parser.parse_args()
    compare(args.before, args.after)
