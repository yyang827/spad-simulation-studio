"""One browser renderer per viewport. Only the small status element is replaced."""
from pathlib import Path
from html import escape
import streamlit as st

ASSETS = Path(__file__).with_name('viewport')
camera = st.components.v2.component(
    'studio_camera',
    js=(ASSETS / 'bundle.js').read_text(encoding='utf8'),
    css=(ASSETS / 'style.css').read_text(encoding='utf8'),
    html=(ASSETS / 'panel.html').read_text(encoding='utf8'),
)


def completed_rgb(folder):
    """Exclude files still being written by Blender (PNG end chunk)."""
    count = 0
    for path in folder.rglob('*.png'):
        try:
            with path.open('rb') as stream:
                stream.seek(-12, 2)
                count += stream.read() == b'\0\0\0\0IEND\xaeB\x60\x82'
        except OSError:
            continue
    return count


def mount(slot, scene, frames):
    with slot.container(key='camera_panel'):
        camera(key='camera_orbit', data=scene)
        marker = st.empty()

    def update(stage='', done=None, state='busy'):
        fraction = '' if done is None else str(done / frames)
        if done is not None:
            stage += f' · {done / frames:.0%} · {done}/{frames} frames'
        marker.html(f'<span hidden id="camera-status" data-state="{state}" '
                    f'data-fill="{fraction}">{escape(stage)}</span>')

    update(state='idle')
    return update
