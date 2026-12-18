import os
from command_monitor import run_command
from pathlib import Path

DEPS = Path.home() / ".spad_blender_deps"


def setup_blender_dependencies(progress=None, log_sink=None):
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

        run_command(cmd, timeout=900, progress=progress, log_sink=log_sink)

        marker.touch()

    return os.environ.copy()

def create_blender_wrapper(blender):
    import shlex

    wrapper = DEPS / "blender-wrapper"

    hook = Path(__file__).resolve().with_name('blender_preview_compat.py')
    script = (
        "#!/bin/sh\n"
        f"export PYTHONPATH={shlex.quote(str(DEPS))}\n"
        'if [ "$1" = "-b" ]; then\n'
        f'  exec {shlex.quote(str(blender))} --background --disable-autoexec '
        f'--python-use-system-env --python {shlex.quote(str(hook))} "$@"\n'
        'fi\n'
        f"exec {shlex.quote(str(blender))} "
        '--python-use-system-env "$@"\n'
    )

    wrapper.write_text(script, encoding="utf-8")
    wrapper.chmod(0o755)

    return str(wrapper)
