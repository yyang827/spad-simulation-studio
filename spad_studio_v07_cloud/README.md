# SPAD Simulation Studio v0.8.4

Local Research Edition — experimental web interface for generating simulated single-photon avalanche diode (SPAD) datasets.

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

VisionSIM factor is not calibrated PPP. The native model is idealized, not a calibrated physical sensor model; PDE, dead time and afterpulsing are not validated. Video inputs do not provide true depth or camera pose. Ground truth accuracy has not been quantitatively validated. Only trusted bundled scenes are supported; arbitrary uploaded .blend files are intentionally disabled. Subprocess timeouts are not a security sandbox. Use only authorized videos. Do not commit private datasets, credentials or virtual environments.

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
while preserving the overall scene structure.

The validation script is available
[here](../validation/validate_dataset.py).

This experiment demonstrates basic dataset usability,
not physical accuracy against real SPAD cameras.

