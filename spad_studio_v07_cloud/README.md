# SPAD Simulation Studio v0.7

Research prototype: RGB videos, authorized YouTube videos, RGB frame ZIPs, and **trusted built-in Blender scenes** → temporal interpolation → Bernoulli SPAD packed NPY ZIP. Separate NPY→PNG converter with automatic ZIP width detection.

## Windows local run

```powershell
cd F:\spad_studio_v07
py -m pip install -r requirements.txt
py -m streamlit run app.py --server.port 8502
```

Blender scenes need Blender 4.2+ on the server. Set `BLENDER_EXECUTABLE` to your Blender executable (e.g. `F:\blender-4.2.23-windows-x64\blender.exe`) or add Blender to PATH. For Streamlit Community Cloud, `packages.txt` requests apt Blender, **but its installation, version, memory usage, and rendering performance are not guaranteed**. If deployment fails, use a separate Blender worker/server.

## Cloud deployment

Upload root files to a GitHub repository, deploy `app.py` on Streamlit Community Cloud. Check deployment logs for Blender installation and OpenCV dependencies. Avoid large jobs on free compute. Do not commit videos or private data. YouTube downloading may fail due to restrictions.

## Safety and limitations

Only bundled scene names can be executed; uploaded `.blend` files are intentionally NOT supported. Blender scenes may embed Python code, and public arbitrary scene rendering requires isolated workers, strict resource quotas, and an abuse prevention layer. Rendering has a 180-second subprocess timeout, but is not a full resource sandbox. No calibrated SPAD physics (PDE, dead time, afterpulsing). RIFE not bundled. The 60-frame limit applies to source video frames and built-in scene renders.

ZIP metadata now includes `image_width` and `image_height`. Old dataset ZIPs can infer width from RGB reference PNGs. Standalone packed NPY files still require width input: packed bytes do not preserve padding information.
