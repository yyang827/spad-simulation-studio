
import io
import json
import zipfile
import cv2
import numpy as np
import matplotlib.pyplot as plt
from PIL import Image

# 1. Load dataset
with zipfile.ZipFile("visionsim_dataset.zip") as z:

    meta = json.loads(z.read("spad/transforms.json"))

    packed = np.load(
        io.BytesIO(z.read("spad/0000.npy")),
        allow_pickle=False
    )

    spad = np.unpackbits(
        packed, axis=2, count=meta["w"],
        bitorder="big"
    ).astype(np.float32)

    rgb_files = sorted(
        name for name in z.namelist()
        if name.startswith("frames/")
        and name.endswith(".png")
    )

    rgb = np.stack([
        np.array(
            Image.open(
                io.BytesIO(z.read(name))
            ).convert("RGB")
        )
        for name in rgb_files
    ])

assert len(rgb) == len(spad)

n, h, w, c = spad.shape

# 2. Accumulation without compensation
without_flow = spad.mean(axis=0)

# 3. Use first RGB frame as reference
reference = cv2.cvtColor(
    rgb[0], cv2.COLOR_RGB2GRAY
)

x, y = np.meshgrid(
    np.arange(w, dtype=np.float32),
    np.arange(h, dtype=np.float32)
)

total = spad[0].copy()
weights = np.ones((h, w), dtype=np.float32)

# 4. Estimate optical flow and align frames
for i in range(1, n):

    current = cv2.cvtColor(
        rgb[i], cv2.COLOR_RGB2GRAY
    )

    flow = cv2.calcOpticalFlowFarneback(
        reference, current, None,
        0.5, 3, 15, 3, 5, 1.2, 0
    )

    map_x = x + flow[:, :, 0]
    map_y = y + flow[:, :, 1]

    valid = (
        (map_x >= 0) & (map_x <= w - 1) &
        (map_y >= 0) & (map_y <= h - 1)
    )

    aligned = cv2.remap(
        spad[i],
        map_x,
        map_y,
        cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT
    )

    total += aligned * valid[:, :, None]
    weights += valid

    print(f"Aligned frame {i + 1}/{n}")

# 5. Accumulation with compensation
with_flow = total / weights[:, :, None]

# 6. Display results
fig, axes = plt.subplots(
    1, 4, figsize=(18, 6)
)

images = [
    rgb[0],
    spad[0],
    without_flow,
    with_flow
]

titles = [
    "Reference RGB",
    "Single SPAD Frame",
    "Without Compensation",
    "With RGB Flow Compensation"
]

for ax, image, title in zip(
    axes, images, titles
):
    ax.imshow(np.clip(image, 0, 1)
              if image.dtype != np.uint8
              else image)
    ax.set_title(title, fontsize=13)
    ax.axis("off")

fig.suptitle(
    "SPAD Motion Compensation Experiment",
    fontsize=20,
    fontweight="bold"
)

fig.text(
    0.5, 0.03,
    f"{n} Frames | {meta['fps']} FPS | "
    f"{w} x {h} | RGB-based Optical Flow",
    ha="center",
    fontsize=12
)

plt.tight_layout(
    rect=[0, 0.07, 1, 0.90],
    pad=2
)

plt.savefig(
    "motion_compensation_result.png",
    dpi=300,
    bbox_inches="tight",
    pad_inches=0.3
)

plt.show()

print("Motion compensation experiment complete.")
