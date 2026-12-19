# SPAD Simulation Studio — Preliminary Validation

These experiments evaluate dataset usability, multi-frame accumulation, and motion alignment using a synthetic VisionSIM dataset generated with SPAD Simulation Studio. They do not establish physical accuracy against a real SPAD sensor.

## Experimental settings

| Parameter | Value |
|---|---|
| Scene | Rotating Cube |
| Camera motion | Linear |
| Camera travel | 0.5 Blender units |
| Object rotation | 30 degrees |
| Resolution | 256 × 256 |
| Frame rate | 120 FPS |
| Frames | 12 |
| Area light energy | 650 |
| VisionSIM factor | 1.0 (not calibrated PPP) |
| Random seed | 42 |
| Depth and optical flow | Enabled |

## Experiment 1 — Dataset validation and accumulation

Script: [validate_dataset.py](validate_dataset.py)

The script checks ZIP integrity, decodes packed SPAD arrays, checks their dimensions and binary values, checks RGB frame count and metadata, and reports camera displacement and depth/flow file counts.

![Dataset validation](validation_result.png)

For binary observations $X_t$, the accumulated image is the temporal mean $\hat p=\frac{1}{N}\sum_{t=1}^{N}X_t$. Under a static scene with independent Bernoulli observations of constant probability $p$, its variance is $p(1-p)/N$. The moving scene used here does not satisfy the constant-probability assumption everywhere.

The 4-frame and 12-frame averages show reduced visible random noise, but motion can introduce blur. This is a dataset usability check rather than a calibrated sensor test.

## Experiment 2 — RGB-assisted SPAD motion compensation

Script: [motion_compensation.py](motion_compensation.py)

Farneback optical flow is estimated between the first RGB frame and each subsequent RGB frame. OpenCV remapping aligns the corresponding SPAD observations to the reference frame using bilinear interpolation. In-bounds contributions are averaged using per-pixel weights.

![Motion compensation](motion_compensation_result.png)

Some cube boundaries appear sharper after compensation. This is a qualitative observation; no quantitative SPAD reconstruction improvement is established. The method uses RGB-estimated flow, not SPAD-only flow or exported ground-truth flow. Interpolation and occlusions can affect the comparison.

## Experiment 3 — Exported optical flow alignment

Scripts: [inspect_flow.py](inspect_flow.py), [check_flow_direction.py](check_flow_direction.py), [validate_flow.py](validate_flow.py)

The first two scripts inspect EXR channel magnitudes and test coordinate signs on the first adjacent RGB pair. For this dataset, the selected sampling map is `(x - B, y + A)`, using EXR channels B and A. This empirical convention should be rechecked for other datasets or software versions.

The third script aligns each subsequent RGB frame to its preceding frame and compares normalized RGB mean squared error (MSE) over the same in-bounds pixel mask before and after alignment.

![Optical flow validation](flow_validation_result.png)

| Metric | Reported result |
|---|---:|
| Mean MSE before alignment | 0.00018606489 |
| Mean MSE after alignment | 0.000059333095 |
| Relative reduction in mean MSE | 68.11% |
| Improved adjacent frame pairs | 11 / 11 |

Relative reduction is calculated as $100(1-\overline{MSE}_{after}/\overline{MSE}_{before})$.

Pair 10 shows very little improvement and requires investigation. These results are preliminary evidence of RGB alignment consistency, not proof of exact flow accuracy or improved SPAD reconstruction. The sign convention was selected using the same sequence; independent testing and occlusion-aware evaluation remain necessary.

## Reproduction instructions

1. Follow the [Studio installation guide](../spad_studio_v07_cloud/README.md).
2. Generate a native VisionSIM dataset using the settings above and download the ZIP.
3. Save it as `visionsim_dataset.zip` in this validation directory. The original experimental ZIP is not included in the repository; regenerated results may differ.
4. Open a terminal in this directory and install the validation dependencies in a Python 3.12 environment:

```powershell
python -m pip install numpy pillow matplotlib opencv-python OpenEXR
```

5. Run the scripts:

```powershell
python validate_dataset.py
python motion_compensation.py
python inspect_flow.py
python check_flow_direction.py
python validate_flow.py
```

Close each plot window to finish its script. The plotting scripts write PNG results into the current directory and may overwrite existing figures.

## Limitations and future work

- One synthetic scene and one reported random seed; broader testing is needed.
- Packed-array decoding assumes big-endian bit order within each byte; independent verification is pending.
- No calibrated real-sensor comparison or quantitative SPAD reconstruction evaluation.
- No explicit occlusion handling or independent ground-truth flow error measurement.
- Future work: static-scene noise tests, additional motion and illumination settings, photon-budget comparisons, SPAD-only motion estimation, and real-sensor validation.

### Camera viewport regression check

Generate a native ZIP from each revision with identical Blender and VisionSIM
versions, settings and seed. Run this check using the studio's Python environment.

```sh
python validation/compare_camera_runs.py before.zip after.zip
```

This checks archive membership, run settings, camera metadata, decoded RGB
pixels and packed SPAD arrays. It does not compare timing, internal SQLite or
Blender serialization, or EXR values.

### Blender 4.3 preview compatibility

On the Linux cloud worker, VisionSIM 0.2.0 sets zero gamma on Raw depth and
flow preview PNGs. Blender 4.3.2 passes the reciprocal to OpenColorIO and the
worker can exit during compositing. The Blender startup hook changes only
those zero-gamma PNG outputs to identity gamma. It leaves EXR nodes, RGB
output, and the saved scene alone.

To check this path, export a two-frame Rotating Cube dataset with both EXR
options enabled, 128 pixels, 120 FPS, factor 1 and seed 42. Use the same Blender
installation and the exported trusted scene for a control with auxiliary PNGs
disabled. From the repository root, use fresh paths and the studio environment.

```sh
visionsim blender.render-animation scene.blend control --frame-start 1 --frame-end 2 \
  --config.width 128 --config.height 128 --config.no-autoexec \
  --config.include-depths --config.include-flows --config.no-previews
visionsim emulate.spad --input-dir control/frames --output-dir control/spad --factor 1.0 --seed 42
python validation/check_preview_compat.py control visionsim_dataset.zip
```

Use the same Blender executable or dependency wrapper for the control via
`--config.executable` if necessary. The check requires OpenEXR 3.3+ and
compares decoded EXR channels, RGB pixels, SPAD arrays and camera metadata.
It also verifies the preview frame indices and dimensions.
