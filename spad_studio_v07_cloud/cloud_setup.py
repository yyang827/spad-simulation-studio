import os
import subprocess
from pathlib import Path

DEPS = Path.home() / ".spad_blender_deps"


def setup_blender_dependencies():
    DEPS.mkdir(parents=True, exist_ok=True)

    marker = DEPS / ".installed"

    if not marker.exists():
        cmd = [
            "/usr/bin/python3.13",
            "-m", "pip",
            "install",
            "--target", str(DEPS),
            "--no-cache-dir",
            "visionsim==0.2.0"
        ]

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=900
        )

        if result.returncode != 0:
            raise RuntimeError(
                "Cloud dependency installation failed:\n"
                + result.stdout + "\n"
                + result.stderr
            )

        marker.touch()

    env = os.environ.copy()
    old_path = env.get("PYTHONPATH", "")

    env["PYTHONPATH"] = str(DEPS) + (
        os.pathsep + old_path if old_path else ""
    )

    return env