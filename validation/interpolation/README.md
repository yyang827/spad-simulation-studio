# Experiment 4 — How well can we fill in missing video frames?

[中文入门说明](README.zh-CN.md) · [Slow-motion video](examples/comparison.mp4) · [Results by scene](data/summary.csv) · [All experiments](../README.md)

Imagine you can see a moving ball in frames 49 and 57. Where is the ball halfway between them, in frame 53? Estimating that missing picture is called **temporal interpolation**. We asked Blender to render the answer first and kept it hidden until we scored the predictions.

| Blender reference | Repeat | Linear blend | Optical flow |
| --- | --- | --- | --- |
| ![Direct render of frame 53](examples/reference.png) | ![Ball remains too far left and too high](examples/Repeat.png) | ![Two overlapping copies of the ball](examples/Linear.png) | ![Ball near the correct position with a rough upper edge](examples/Flow.png) |
| The answer | Keeps the earlier picture | Mixes the two images equally at the midpoint | Estimates how pixels move, shifts both images and blends them |

**Look at the top edge of the ball.** Optical flow places the ball close to its actual position but distorts the outline. This is the frame with the largest optical flow error in our test. Pause the [comparison video](examples/comparison.mp4) at **18.2 seconds**. Brighter areas below each prediction show larger errors. The video plays at 1/24 speed. The error maps show a central crop with brightness multiplied by six. Scores use full, uncompressed RGB pixel values. If GitHub cannot play the video, choose **Download raw file**.

## How we made a fair comparison

1. Render 65 pictures at 240 frames per second (FPS) for each of three scenes.
2. Keep every eighth picture, starting at frame 1. Frames **1, 9, 17, 25, 33, 41, 49, 57 and 65** form the 30 FPS input. All three methods receive exactly these nine pictures.
3. Fill seven missing pictures in each of the eight gaps. This restores the 240 FPS timeline. For example, frames 2 through 8 are predictions between frames 1 and 9.
4. Score only the missing frames. That gives 56 per clip and **168 per method**. Counting the nine original inputs would reward each method for copying pictures it already saw.

## Which method came closest?

| Method | MSE ↓ | PSNR ↑ | SSIM ↑ | Frames with lowest MSE |
| --- | ---: | ---: | ---: | ---: |
| Repeat | 0.0027035 | 29.04 dB | 0.95819 | 0 / 168 |
| Linear | 0.0008064 | 33.98 dB | 0.97037 | 4 / 168 |
| Optical flow | **0.0002232** | **39.60 dB** | **0.98683** | **164 / 168** |

- **Mean squared error (MSE)** measures how much corresponding pixel values differ. We scale RGB to 0–1, square each difference and average over all pixels and channels. Zero means an exact match.
- **Peak signal-to-noise ratio (PSNR)** expresses pixel error in decibels. Higher is better. We calculate −10 log₁₀(MSE) separately for each frame before averaging.
- **Structural similarity (SSIM)** compares local brightness, contrast and structure. Closer to 1 is better. We average the RGB channels using a uniform 7 × 7 window, sample covariance and a data range of 255.

Optical flow reduced average MSE by **72.3% versus Linear** and **91.7% versus Repeat**. The reduction is 1 minus the ratio of the two mean errors. It measures how much error fell, not the percentage of pixels predicted correctly.

| Scene | Optical flow wins | What to look for |
| --- | ---: | --- |
| Rotating Cube | 52 / 56 | Linear won on frames 26, 30, 31 and 32, all within the same gap between 25 and 33. |
| Orbiting Sphere | 56 / 56 | Optical flow had its lowest average MSE here. |
| Bouncing Ball | 56 / 56 | Optical flow won every frame but still had its highest average MSE here. |

For similar clips, try optical flow first and inspect moving edges. Large, unchanged backgrounds can hide local errors in a frame average. Each scene uses one short trajectory. Adjacent frames are related and cannot be treated as 168 independent experiments. Real footage, larger time gaps, motion blur and different speeds need separate tests.

## Why this matters for SPAD simulation

Dataset Generator uses RGB brightness to estimate the probability that a detector fires during a frame. It then samples a binary value, 0 or 1. Two random samples can differ even with identical input. To isolate interpolation error, we compare **probabilities before sampling**.

We use a fixed photon rate of 1 mean photon per pixel (PPP) per input interval. At 8× this gives 0.125 PPP per output frame, with zero dark counts. Each image is converted to linear RGB and divided by its own mean over all channels and pixels. Multiplying by 0.125 gives the expected count λ. The idealized probability of at least one detection is 1 − exp(−λ).

The mean absolute difference from the reference probability was **0.5961 percentage points for Repeat, 0.3814 for Linear and 0.1830 for optical flow**. A change from 10% to 11%, for example, is one percentage point. These results cover the Studio's idealized model. They do not establish physical sensor accuracy or final reconstruction quality.

[Experiment 3](../README.md) checks alignment of existing frames using exported flow. Here we use OpenCV Farnebäck motion estimates in both directions to predict missing RGB frames. We did not use the exported flow, RIFE or native VisionSIM for this comparison.

## Reproduce the scores without Blender

The [summary](data/summary.csv) and [per-frame results](data/metrics.csv) are readable on GitHub. To calculate them yourself, download the whole repository via **Code → Download ZIP**, extract it, and open PowerShell in `validation/interpolation`. Use Python 3.12. The following commands install the scoring tools in a separate environment, run the experiment and check the Studio's ZIP export.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe evaluate.py --check
.\.venv\Scripts\python.exe verify.py
```

On Linux or macOS, use `python3.12` for the first command and `.venv/bin/python` for the other three. The published run used Linux and Python 3.12.16 with [these dependencies](requirements.txt).

- [evaluate.py](evaluate.py) restores the three losslessly stored sequences, verifies the decoded RGB hashes against [frames.csv](data/frames.csv) and runs the [Studio methods](../../spad_studio_v07_cloud/engine.py). Expect **81** preserved inputs (9 × 3 scenes × 3 methods) and **504** matching score rows (168 × 3). The comparison uses relative tolerance 1e−6 and absolute tolerance 1e−10. If a different build changes the results, compare the new CSV with the published one.
- [verify.py](verify.py) runs the Studio export with seed 42. Expect nine lines ending in `OK`. It checks the RGB images, recomputes MSE and checks packed binary arrays against the same seeded sampling model.
- Each run writes to `output/` and may replace previous local results. Compare `output/reference/bounce/0053.png` with `output/predictions/bounce/Flow/0053.png`. Published files stay in `data/`. The CSV uses one-based frame numbers. The probability errors are fractions, so multiply by 100 for percentage points.

## Render the scenes again (optional)

The [scene builder](../../spad_studio_v07_cloud/virtual_camera_scene.py) and interpolation code used for the published results came from [b1d42f7](https://github.com/yyang827/spad-simulation-studio/tree/b1d42f7576f65c1330ad96be478e799b39ac88b7/spad_studio_v07_cloud). The scripts import the version in your checkout.

[render.py](render.py) uses Blender 4.3.2 with Cycles on CPU in place of the scene builder's default EEVEE. Each 256 × 256 RGB image uses 64 samples, seed 42, two maximum bounces and area light energy 650. Adaptive sampling, denoising, motion blur and dithering are off.

| Scene | Camera | Object motion angle parameter |
| --- | --- | ---: |
| Rotating Cube | Linear, travel 0.5 Blender units | 90° |
| Orbiting Sphere | Static | 180° |
| Bouncing Ball | Static | 360° |

With Blender on PATH or `BLENDER_EXECUTABLE` set to its executable path, run these in the same PowerShell window. Renders go to `output/rendered/`. Blender builds and hardware can affect the pixels, so use the bundled references for the baseline check.

```powershell
.\.venv\Scripts\python.exe render.py
.\.venv\Scripts\python.exe evaluate.py --rendered
```
