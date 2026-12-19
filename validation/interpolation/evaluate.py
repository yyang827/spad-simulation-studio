"""Temporal interpolation benchmark. Only 9 retained images go into each method."""

from pathlib import Path
import argparse, sys
import csv, math, hashlib, platform
import numpy as np
from PIL import Image
from skimage.metrics import structural_similarity
import cv2, skimage, PIL
from render import configs, here, root as base, studio

sys.path.insert(0, str(studio))
import engine


def read_reference(key, rendered=False):
    if rendered:
        return np.stack(
            [
                np.array(
                    Image.open(base / "rendered" / key / f"{n:04d}.png").convert("RGB")
                )
                for n in range(1, 66)
            ]
        )
    # Frame 1 is stored directly. Later frames are differences modulo 256.
    # Inverse cumulative sums recover the original RGB bytes without loss.
    with np.load(here / "data" / f"{key}.npz", allow_pickle=False) as packed:
        return np.cumsum(packed["rgb_deltas"], axis=0, dtype=np.uint8)


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def compare_to_baseline(rows):
    expected = read_csv(here / "data" / "metrics.csv")
    keys = ("mse", "ssim", "psnr_db", "detection_probability_mae")
    for a, b in zip(rows, expected, strict=True):
        label = (a["scene"], a["method"], str(a["frame"]))
        if label != (b["scene"], b["method"], b["frame"]):
            raise ValueError(f"Unexpected row order at {label}")
        np.testing.assert_allclose(
            [a[k] for k in keys],
            [float(b[k]) for k in keys],
            rtol=1e-6,
            atol=1e-10,
            err_msg=str(label),
        )
    print("All 504 rows match the published metrics within tolerance.")


methods = {
    "Repeat": engine.interpolate_repeat,
    "Linear": engine.interpolate_linear,
    "Flow": engine.interpolate_optical_flow,
}


def prob(rgb):
    # Same mapping as engine.generate_zip with fixed rate, PPP=1 / input interval, dark=0.
    linear = engine.srgb_to_linear(rgb)
    expected = (1 / 8) * (linear / max(float(linear.mean()), 1e-8))
    return -np.expm1(-expected)


def write_csv(name, rows):
    with (base / name).open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def score(rendered=False, check_baseline=False):
    hashes = {
        (r["scene"], int(r["frame"])): r["rgb_sha256"]
        for r in read_csv(here / "data" / "frames.csv")
    }
    cv2.setNumThreads(1)
    out = base / "predictions"
    rows = []
    refs = []
    check = 0
    for key, *_ in configs:
        print("Scoring", key, flush=True)
        src = base / "reference" / key
        src.mkdir(exist_ok=True, parents=True)
        paths = [src / f"{i:04d}.png" for i in range(1, 66)]
        rgb = read_reference(key, rendered)
        assert rgb.shape == (65, 256, 256, 3) and rgb.dtype == np.uint8
        for i, path in enumerate(paths):
            digest = hashlib.sha256(rgb[i].tobytes()).hexdigest()
            if not rendered and digest != hashes[key, i + 1]:
                raise ValueError(f"Corrupt reference: {key} frame {i+1}")
            Image.fromarray(rgb[i]).save(path, compress_level=1)
            refs.append(
                dict(
                    scene=key,
                    frame=i + 1,
                    time_ms=i * 1000 / 240,
                    role="input" if i % 8 == 0 else "test",
                    file=path.relative_to(base).as_posix(),
                    rgb_sha256=digest,
                )
            )
        # Only give the interpolators frames 1, 9, ..., 65.
        inputs = rgb[::8].copy()
        assert len(inputs) == 9
        for method, fn in methods.items():
            target = out / key / method
            target.mkdir(exist_ok=True, parents=True)
            pred = list(fn(inputs.copy(), 8))
            assert len(pred) == len(rgb)
            for k, (est, gt) in enumerate(zip(pred, rgb)):
                assert est.shape == gt.shape and est.dtype == gt.dtype
                # Original inputs must be preserved, but never count as predictions.
                if k % 8 == 0:
                    np.testing.assert_array_equal(est, gt)
                    check += 1
                    continue
                Image.fromarray(est).save(target / f"{k+1:04d}.png", compress_level=1)
                mse = np.mean(((est.astype(float) - gt) / 255.0) ** 2)
                ssim = structural_similarity(
                    est,
                    gt,
                    data_range=255,
                    channel_axis=2,
                    win_size=7,
                    gaussian_weights=False,
                    use_sample_covariance=True,
                )
                pmae = np.mean(np.abs(prob(est) - prob(gt)), dtype=np.float64)
                rows.append(
                    dict(
                        scene=key,
                        method=method,
                        frame=k + 1,
                        time_ms=k * 1000 / 240,
                        left=8 * (k // 8) + 1,
                        right=8 * (k // 8) + 9,
                        offset=k % 8,
                        mse=mse,
                        psnr_db=-10 * math.log10(mse) if mse else float("inf"),
                        ssim=ssim,
                        detection_probability_mae=pmae,
                    )
                )
    assert check == 81 and len(rows) == 504
    write_csv("frames.csv", refs)
    write_csv("metrics.csv", rows)
    summary = []
    for scene in [c[0] for c in configs] + ["all"]:
        for method in methods:
            data = [
                r
                for r in rows
                if r["method"] == method and (scene == "all" or r["scene"] == scene)
            ]
            matches = [x for x in rows if x["scene"] == scene or scene == "all"]
            winners = sum(
                r["mse"]
                == min(
                    t["mse"]
                    for t in matches
                    if t["scene"] == r["scene"] and t["frame"] == r["frame"]
                )
                for r in data
            )
            means = {
                m: float(np.mean([r[m] for r in data]))
                for m in ("mse", "psnr_db", "ssim", "detection_probability_mae")
            }
            summary.append(
                dict(
                    scene=scene,
                    method=method,
                    n=len(data),
                    lowest_mse_frames=winners,
                    **means,
                )
            )
    write_csv("summary.csv", summary)
    print("Anchors passed:", check)
    print((base / "summary.csv").read_text())
    print(
        "Python",
        platform.python_version(),
        "OpenCV",
        cv2.__version__,
        "NumPy",
        np.__version__,
        "scikit-image",
        skimage.__version__,
        "Pillow",
        PIL.__version__,
    )
    if check_baseline:
        compare_to_baseline(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--rendered",
        action="store_true",
        help="Use local PNGs from render.py instead of bundled reference RGB.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Compare every score against the published CSV.",
    )
    args = parser.parse_args()
    score(args.rendered, args.check)
