
import io
import json
import zipfile
import numpy as np
import matplotlib.pyplot as plt
from PIL import Image

# 1. Open dataset
with zipfile.ZipFile("visionsim_dataset.zip", "r") as z:

    # Check ZIP integrity
    assert z.testzip() is None
    print("ZIP integrity: PASS")

    # 2. Read metadata
    meta = json.loads(z.read("spad/transforms.json"))
    settings = json.loads(z.read("studio_settings.json"))

    width = meta["w"]
    height = meta["h"]
    fps = meta["fps"]

    # 3. Load SPAD data
    packed = np.load(
        io.BytesIO(z.read("spad/0000.npy")),
        allow_pickle=False
    )

    spad = np.unpackbits(
        packed, axis=2, count=width, bitorder="big"
    )

    # 4. Check SPAD data
    assert spad.shape == (
        settings["frames"], height, width, 3
    )
    assert np.all((spad == 0) | (spad == 1))
    assert fps == settings["fps"]

    print("SPAD format: PASS")
    print("Packed shape:", packed.shape)
    print("Decoded shape:", spad.shape)
    print("Unique values:", np.unique(spad))
    print("FPS:", fps)
    print("Detection fraction:", spad.mean())

    # 5. Read RGB images
    rgb_files = sorted(
        name for name in z.namelist()
        if name.startswith("frames/")
        and name.endswith(".png")
    )

    assert len(rgb_files) == len(spad)

    rgb = np.array(
        Image.open(
            io.BytesIO(z.read(rgb_files[0]))
        ).convert("RGB")
    )

    assert rgb.shape == (height, width, 3)
    print("RGB reference: PASS")

    # 6. Check camera movement
    positions = np.array([
        np.array(frame["transform_matrix"])[:3, 3]
        for frame in meta["frames"]
    ])

    distance = np.linalg.norm(
        positions[-1] - positions[0]
    )

    print("Camera start:", positions[0])
    print("Camera end:", positions[-1])
    print("Camera displacement:", distance)

    # 7. Count depth and flow files
    depth_files = [
        name for name in z.namelist()
        if name.startswith("depths/")
        and name.endswith(".exr")
    ]

    flow_files = [
        name for name in z.namelist()
        if name.startswith("flows/")
        and name.endswith(".exr")
    ]

    print("Depth files:", len(depth_files))
    print("Optical flow files:", len(flow_files))

# 8. SPAD accumulation
single = spad[0]
accum4 = spad[:4].mean(axis=0)
accum_all = spad.mean(axis=0)

# 9. Plot results
fig, axes = plt.subplots(1, 4, figsize=(18, 6))

images = [rgb, single * 255, accum4, accum_all]

titles = [
    "Original RGB",
    "Single SPAD Frame",
    "4-Frame Accumulation",
    f"{len(spad)}-Frame Accumulation"
]

for ax, image, title in zip(axes, images, titles):
    ax.imshow(image)
    ax.set_title(title)
    ax.axis("off")

fig.suptitle(
    "SPAD Simulation Studio - Dataset Validation",
    fontsize=20,
    fontweight="bold"
)

plt.tight_layout(rect=[0, 0, 1, 0.90], pad=2.0)

plt.savefig(
    "validation_result.png",
    dpi=300,
    bbox_inches="tight",
    pad_inches=0.3
)

plt.show()
print("Validation image saved.")
