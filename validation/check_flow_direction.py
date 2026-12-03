
import io
import zipfile
import tempfile
from pathlib import Path
import cv2
import OpenEXR
import numpy as np
from PIL import Image

with zipfile.ZipFile("visionsim_dataset.zip") as z:

    rgb_files = sorted(
        f for f in z.namelist()
        if f.startswith("frames/")
        and f.endswith(".png")
    )

    flow_files = sorted(
        f for f in z.namelist()
        if f.startswith("flows/")
        and f.endswith(".exr")
    )

    rgb = [
        np.array(Image.open(
            io.BytesIO(z.read(f))
        ).convert("RGB")).astype(np.float32) / 255
        for f in rgb_files[:2]
    ]

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "flow.exr"
        path.write_bytes(z.read(flow_files[0]))

        with OpenEXR.File(
            str(path), separate_channels=True
        ) as exr:
            b = exr.channels()["B"].pixels.copy()
            a = exr.channels()["A"].pixels.copy()

h, w = b.shape

x, y = np.meshgrid(
    np.arange(w, dtype=np.float32),
    np.arange(h, dtype=np.float32)
)

# Use the same interior region for all comparisons
margin = int(np.ceil(
    max(np.abs(b).max(), np.abs(a).max())
)) + 2

region = np.s_[margin:-margin, margin:-margin]

def mse(image):
    return np.mean(
        (rgb[0][region] - image[region]) ** 2
    )

print("Without alignment:", mse(rgb[1]))

results = []

for sx in [1, -1]:
    for sy in [1, -1]:

        aligned = cv2.remap(
            rgb[1],
            x + sx * b,
            y + sy * a,
            cv2.INTER_LINEAR
        )

        error = mse(aligned)
        results.append((error, sx, sy))

        print(
            f"X sign: {sx:+d} | "
            f"Y sign: {sy:+d} | "
            f"MSE: {error:.8f}"
        )

best = min(results)

print("\nBest candidate:")
print("MSE:", best[0])
print("X sign:", best[1])
print("Y sign:", best[2])
