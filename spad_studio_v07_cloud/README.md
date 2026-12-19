# SPAD Simulation Studio v0.8.5

**Research Workbench Edition** — experimental web interface for generating simulated single-photon avalanche diode (SPAD) datasets.

The studio integrates existing simulation tools into a graphical workflow for researchers who may not be familiar with Blender or VisionSIM command-line tools.

![Virtual Camera Simulation workbench](screenshots/virtual_camera.png)

*Actual local run: rendered RGB, binary SPAD, depth and optical flow previews, eight-frame mean accumulation, and configurable simulation properties.*

## What is new in v0.8.5

- Light research-workbench theme and top-level workspace navigation.
- Side-by-side camera previews and grouped, collapsible simulation properties.
- All three existing workspaces passed developer-reported local functional checks. This release focuses on interface improvements, not a new sensor model.

## Workspaces

- Dataset Generator: local videos, authorized YouTube videos, RGB frame ZIPs and trusted built-in Blender scenes; optional temporal interpolation and idealized Bernoulli sampling.
- Virtual Camera Simulation: direct Blender rendering with VisionSIM, without image interpolation; configurable camera motion, scene, frame rate, resolution and lighting. Export RGB, packed binary SPAD, camera metadata and optional depth and optical flow EXR files. Synchronized previews and progress diagnostics are included.
- SPAD Data Converter: legacy per-frame packed NPY to PNG conversion. Native multi-frame VisionSIM arrays are not supported by this converter.

## Windows installation

Install 64-bit Python 3.12, Blender (5.2 tested) and FFmpeg. Make Blender and FFmpeg available on PATH. Download or clone this repository and open PowerShell in `spad_studio_v07_cloud`.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\setup_windows.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\run_windows.ps1
```

If Blender is not on PATH, pass `-BlenderExecutable "C:\path\to\blender.exe"` to both scripts, replacing the example path. Setup creates or reuses `.venv-visionsim`, installs requirements and runs VisionSIM post-install (which installs dependencies into Blender's Python environment). Internet access, disk space and permission to modify that environment are required. Review scripts before running them; the execution policy override applies only to the launched process.

Open http://localhost:8501. Stop with Ctrl+C. No public network binding is enabled by the launch script.

## First test

Select Virtual Camera Simulation, Rotating Cube, 120 FPS, 5 frames, 128 pixels, Linear camera motion, travel 0.5, rotation 30 degrees, light 650, factor 1, seed 42. Enable depth and flow. Generate and inspect previews and download the dataset ZIP.

## Status and limitations

The core workflow has run successfully on the developer's Windows computer using Blender 5.2 and VisionSIM 0.2.0. The new installation scripts and unified Python 3.12 environment require testing on a fresh installation. macOS and Linux are not validated. Free Streamlit hosting has rendered basic Blender scenes but the full VisionSIM workflow timed out; complete cloud support is not claimed.

VisionSIM factor is not calibrated PPP. The native model is idealized, not a calibrated physical sensor model; PDE, dead time and afterpulsing are not validated. Video inputs do not provide true depth or camera pose. Preliminary optical-flow alignment tests are reported below; absolute flow accuracy, depth accuracy and physical sensor accuracy remain unvalidated. Only trusted bundled scenes are supported; arbitrary uploaded .blend files are intentionally disabled. Subprocess timeouts are not a security sandbox. Use only authorized videos. Do not commit private datasets, credentials or virtual environments.

## Dependencies and attribution

Built with Streamlit, Blender, VisionSIM, NumPy, OpenCV, Pillow, yt-dlp and psutil. See [VisionSIM](https://github.com/wision-lab/visionsim) and [Blender](https://www.blender.org/) for upstream documentation, licensing and citation information. This project is an integration prototype, not a replacement for those tools.


## Preliminary Dataset Validation

The generated SPAD dataset was independently loaded,
decoded, and processed using Python.

![SPAD Accumulation Test](../validation/validation_result.png)

### Experimental Settings

- Scene: Rotating Cube
- Resolution: 256 x 256
- Frame rate: 120 FPS
- Number of frames: 12
- VisionSIM factor: 1.0
- Random seed: 42

Multi-frame accumulation reduces visible random noise
while preserving the overall scene structure, although motion can introduce blur.

The validation script is available
[here](../validation/validate_dataset.py).

This experiment demonstrates basic dataset usability,
not physical accuracy against real SPAD cameras.


## Preliminary Motion and Optical Flow Experiments

An independent Python experiment used RGB-based Farneback optical flow to align binary SPAD frames before averaging. The resulting preview showed qualitative improvement in some cube edges compared with uncompensated averaging. This is not a SPAD-only flow method or a quantitative reconstruction benchmark.

A separate experiment used exported VisionSIM flow EXR data to align adjacent RGB frames in the 12-frame rotating-cube sequence. The tested mapping used the B and A channels with horizontal sign reversal.

| RGB alignment metric | Result |
| --- | ---: |
| Mean MSE before alignment | 0.00018606489 |
| Mean MSE after alignment | 0.000059333095 |
| Relative reduction in mean MSE | 68.11% |
| Improved adjacent frame pairs | 11 / 11 |

These are developer-reported preliminary results on one simulated sequence. They measure RGB alignment, not SPAD reconstruction accuracy or absolute optical-flow accuracy. One pair showed only a small improvement. The motion-compensation and flow-validation scripts and plots are not included in this documentation update.

## Experiment 4 — Predicting missing RGB frames

How well can Dataset Generator fill the seven missing frames between two images? We compared Repeat, Linear and Optical Flow with direct Blender renders. At 8× interpolation, Optical Flow had the smallest pixel error on 164 of 168 hidden frames across three short synthetic clips.

[See the pictures and run the test](../validation/interpolation/README.md) · [中文入门说明](../validation/interpolation/README.zh-CN.md)

## Example Local Performance

Single Windows run: Rotating Cube, linear camera travel 0.5 Blender units, object rotation 30 degrees, 12 frames at 120 FPS, 256 x 256 pixels, light energy 650, VisionSIM factor 1.0, seed 42, depth and optical flow enabled.

| Stage | Seconds |
| --- | ---: |
| Create Blender scene | 1.125 |
| Check dependencies | 0.015 |
| VisionSIM startup and ground truth rendering | 8.782 |
| Generate SPAD frames | 2.140 |
| Validate and decode outputs | 0.047 |
| Package dataset | 0.078 |
| Total before report | 12.203 |

Mean detection fraction: 0.2379. Timings are from one run and are not a general performance guarantee.

## Future Work

- Publish reproducible motion-compensation and optical-flow validation experiments.
- Evaluate static-scene accumulation and motion compensation quantitatively.
- Compare simulated measurements with real SPAD data under matched conditions.
- Test fresh Windows installations and investigate cloud deployment limitations.

### Interactive camera preview

Open **Virtual Camera Simulation**. Drag or use one finger to orbit the subject.
Scroll or pinch to zoom. **Reset View** restores the initial orbit and zoom.
These controls only affect the illustration. The simulator uses the values in
Properties. Selecting a new scene updates the preview immediately. Previous
results stay labeled with their original scene until a new run starts.

The red boundary shows the fraction of requested RGB frames with a complete PNG
end chunk. This is a frame count, not an estimate of elapsed or remaining time.
Other stages pulse when there is no reliable count. VisionSIM preallocates SPAD
arrays, so their size cannot measure progress. The final red model indicates
successful dataset creation. The images that follow are actual dataset outputs.

The component requires Streamlit 1.52+ and WebGL 2 for 3D. Status text works
without WebGL. The bundled Three.js module is served locally. To rebuild after
editing JavaScript, run the following from the app directory.

```sh
cd viewport
npm ci
npm run build
```

Commit the updated bundle alongside its source. Node is unnecessary at runtime.
