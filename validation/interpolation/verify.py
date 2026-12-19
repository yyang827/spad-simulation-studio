"""Verify the project's export path and check scores from saved images independently."""

import sys
import csv, io, zipfile
import numpy as np
from PIL import Image
from render import configs, root as base, studio

sys.path.insert(0, str(studio))
import engine
import cv2

cv2.setNumThreads(1)
if not __debug__:
    raise RuntimeError("Run verify.py without -O to enable assertions.")
if not (base / "metrics.csv").exists():
    raise SystemExit("Run evaluate.py first.")
read = lambda p: np.array(Image.open(p).convert("RGB"))
methods = {
    "Repeat": "Repeat (no new motion)",
    "Linear": "Linear blend (not motion GT)",
    "Flow": "Optical flow (CPU, not AI)",
}
with (base / "metrics.csv").open(encoding="utf-8", newline="") as stream:
    rows = {
        (r["scene"], r["method"], int(r["frame"])): r for r in csv.DictReader(stream)
    }
assert len(rows) == 504
for key, *_ in configs:
    ground = [read(base / "reference" / key / f"{n:04}.png") for n in range(1, 66)]
    for m, option in methods.items():
        data, meta, preview = engine.generate_zip(
            ground[::8],
            30,
            8,
            option,
            1.0,
            "Fixed photon rate (PPP per source-frame interval)",
            42,
            {"type": "test"},
            preview_count=65,
        )
        assert (
            len(preview) == 65
            and meta["effective_ppp_per_output_frame"] == 0.125
            and meta["target_fps"] == 240
        )
        rng = np.random.default_rng(42)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            assert (
                len([name for name in z.namelist() if name.startswith("spad_packed/")])
                == 65
            )
            for i, rgb, _ in preview:
                if i % 8 == 0:
                    assert np.array_equal(rgb, ground[i])
                else:
                    assert np.array_equal(
                        rgb, read(base / "predictions" / key / m / f"{i+1:04}.png")
                    )
                    mse = cv2.norm(rgb, ground[i], cv2.NORM_L2SQR) / (255**2 * rgb.size)
                    assert abs(mse - float(rows[key, m, i + 1]["mse"])) < 1e-12
                lin = engine.srgb_to_linear(rgb)
                p = -np.expm1(-(0.125 * (lin / max(float(lin.mean()), 1e-8))))
                bits = np.load(
                    io.BytesIO(z.read(f"spad_packed/frame_{i:06d}.npy")),
                    allow_pickle=False,
                )
                assert np.array_equal(
                    bits, np.packbits(rng.random(p.shape) < p, axis=1)
                )
        print(key, m, "65 RGB frames, packed arrays and held-out MSE OK", flush=True)
