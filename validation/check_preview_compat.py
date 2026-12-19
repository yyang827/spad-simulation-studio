"""Compare a no-preview VisionSIM control directory against a Studio export."""
import argparse
import io
import json
from pathlib import Path
import tempfile
import zipfile

import numpy as np
import OpenEXR
from PIL import Image


def check(control, archive):
    with zipfile.ZipFile(archive) as z, tempfile.TemporaryDirectory() as td:
        meta = json.loads(z.read('spad/transforms.json'))
        if meta != json.loads((control / 'spad/transforms.json').read_text()):
            raise ValueError('SPAD metadata differs')
        count = len(meta['frames'])
        for folder, pattern in [('frames', '*.png'), ('depths', '*.exr'),
                                ('flows', '*.exr'), ('spad', '*.npy')]:
            paths = sorted((control / folder).rglob(pattern))
            if not paths or (folder != 'spad' and len(paths) != count):
                raise ValueError(f'Incomplete control data in {folder}')
            for path in paths:
                name = path.relative_to(control).as_posix()
                payload = z.read(name)
                if path.suffix == '.exr':
                    tmp = Path(td) / 'frame.exr'
                    tmp.write_bytes(payload)
                    a = OpenEXR.File(str(path)).channels()
                    b = OpenEXR.File(str(tmp)).channels()
                    if a.keys() != b.keys():
                        raise ValueError(f'EXR channels differ in {name}')
                    for key in a:
                        np.testing.assert_array_equal(a[key].pixels, b[key].pixels,
                                                      err_msg=f'{name} {key}', strict=True)
                elif path.suffix == '.png':
                    with Image.open(path) as x, Image.open(io.BytesIO(payload)) as y:
                        np.testing.assert_array_equal(np.asarray(x), np.asarray(y), err_msg=name)
                else:
                    np.testing.assert_array_equal(np.load(path), np.load(io.BytesIO(payload)), err_msg=name)
            print(f'{folder}: matched {len(paths)} files')
        for folder in ['previews/depths/', 'previews/flows/forward/']:
            names = [n for n in z.namelist() if n.startswith(folder) and n.endswith('.png')]
            if sorted(int(Path(n).stem) for n in names) != list(range(1, count + 1)):
                raise ValueError(f'Missing or duplicate previews in {folder}')
            for name in names:
                with Image.open(io.BytesIO(z.read(name))) as image:
                    image.load()
                    if image.size != (meta['w'], meta['h']):
                        raise ValueError(f'Wrong dimensions in {name}')
            print(f'{folder}: decoded {count} previews')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('control', type=Path)
    parser.add_argument('archive', type=Path)
    args = parser.parse_args()
    check(args.control, args.archive)
