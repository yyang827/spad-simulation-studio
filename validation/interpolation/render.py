"""Generate reference PNGs with the unmodified Studio scene builder and Blender 4.3.2."""

import os, subprocess, tempfile
from pathlib import Path

here = Path(__file__).resolve().parent
root = here / "output"
studio = here.parents[1] / "spad_studio_v07_cloud"
configs = [
    ("cube", "Rotating Cube", "Linear", 0.5, 90),
    ("orbit", "Orbiting Sphere", "Static", 0, 180),
    ("bounce", "Bouncing Ball", "Static", 0, 360),
]
settings = """import bpy
s=bpy.context.scene
s.cycles.device='CPU'
s.cycles.samples=64
s.cycles.seed=42
s.cycles.use_animated_seed=False
s.cycles.max_bounces=2
s.cycles.use_denoising=False
s.cycles.use_adaptive_sampling=False
s.render.use_motion_blur=False
s.render.dither_intensity=0
s.render.image_settings.color_depth='8'
"""


def render():
    exe = os.getenv("BLENDER_EXECUTABLE", "blender")
    for key, name, motion, distance, rotation in configs:
        with tempfile.TemporaryDirectory() as tmp:
            target = root / "rendered" / key
            target.mkdir(parents=True, exist_ok=True)
            blend = Path(tmp) / "source.blend"
            subprocess.run(
                [
                    exe,
                    "-b",
                    "--factory-startup",
                    "--python-exit-code",
                    "1",
                    "-P",
                    str(studio / "virtual_camera_scene.py"),
                    "--",
                    "--scene",
                    name,
                    "--frames",
                    "65",
                    "--width",
                    "256",
                    "--fps",
                    "240",
                    "--motion",
                    motion,
                    "--distance",
                    str(distance),
                    "--rotation",
                    str(rotation),
                    "--light",
                    "650",
                    "--output",
                    str(blend),
                ],
                check=True,
            )
            subprocess.run(
                [
                    exe,
                    "-b",
                    str(blend),
                    "-t",
                    "8",
                    "-E",
                    "CYCLES",
                    "--python-exit-code",
                    "1",
                    "--python-expr",
                    settings,
                    "-o",
                    str(target / "####"),
                    "-a",
                ],
                check=True,
            )
            assert len(list(target.glob("*.png"))) == 65


if __name__ == "__main__":
    render()
