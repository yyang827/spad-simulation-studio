
import io
import zipfile
import tempfile
from pathlib import Path
import cv2
import OpenEXR
import numpy as np
import matplotlib.pyplot as plt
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

    rgb = np.stack([
        np.array(Image.open(
            io.BytesIO(z.read(f))
        ).convert("RGB")).astype(np.float32) / 255
        for f in rgb_files
    ])

    assert len(rgb_files) == len(flow_files)

    n, h, w, c = rgb.shape

    x, y = np.meshgrid(
        np.arange(w, dtype=np.float32),
        np.arange(h, dtype=np.float32)
    )

    before = []
    after = []

    with tempfile.TemporaryDirectory() as folder:

        path = Path(folder) / "flow.exr"

        for i in range(n - 1):

            path.write_bytes(z.read(flow_files[i]))

            with OpenEXR.File(
                str(path), separate_channels=True
            ) as exr:

                b = exr.channels()["B"].pixels.copy()
                a = exr.channels()["A"].pixels.copy()

            map_x = x - b
            map_y = y + a

            valid = (
                np.isfinite(map_x) &
                np.isfinite(map_y) &
                (map_x >= 0) &
                (map_x <= w - 1) &
                (map_y >= 0) &
                (map_y <= h - 1)
            )

            aligned = cv2.remap(
                rgb[i + 1],
                map_x,
                map_y,
                cv2.INTER_LINEAR
            )

            mse_before = np.mean(
                (rgb[i][valid] -
                 rgb[i + 1][valid]) ** 2
            )

            mse_after = np.mean(
                (rgb[i][valid] -
                 aligned[valid]) ** 2
            )

            before.append(mse_before)
            after.append(mse_after)

            print(
                f"Frame {i+1:02d} -> {i+2:02d} | "
                f"Before: {mse_before:.8f} | "
                f"After: {mse_after:.8f}"
            )

before = np.array(before)
after = np.array(after)

improvement = (
    1 - after.mean() / before.mean()
) * 100

print("\nAverage MSE before:", before.mean())
print("Average MSE after:", after.mean())
print("Improvement:", improvement, "%")
print("Improved pairs:", np.sum(after < before),
      "/", len(before))

# Plot quantitative results
pairs = np.arange(1, n)

fig, ax = plt.subplots(figsize=(11, 6))

ax.plot(
    pairs, before,
    marker="o",
    label="Without Alignment"
)

ax.plot(
    pairs, after,
    marker="s",
    label="With Ground Truth Flow"
)

ax.set_title("Ground Truth Optical Flow Validation")
ax.set_xlabel("Adjacent Frame Pair")
ax.set_ylabel("Mean Squared Error (MSE)")
ax.set_xticks(pairs)
ax.legend()
ax.grid(alpha=0.3)

plt.tight_layout()

plt.savefig(
    "flow_validation_result.png",
    dpi=300,
    bbox_inches="tight"
)

plt.show()
