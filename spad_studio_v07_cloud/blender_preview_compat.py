"""Blender startup hook for the cloud VisionSIM 0.2.0 worker."""
import bpy
from bpy.app.handlers import persistent


@persistent
def fix_preview_gamma(scene):
    # VisionSIM creates the compositor after loading the scene. Its Raw
    # preview preset uses gamma 0, which Blender 4.3 turns into an invalid
    # reciprocal exponent in OpenColorIO. Use identity gamma for PNGs only.
    if not scene.node_tree:
        return
    for node in scene.node_tree.nodes:
        if node.type != 'OUTPUT_FILE' or node.label not in {
            'Preview Depth Output', 'Forward Flow Preview Output',
            'Backward Flow Preview Output',
        }:
            continue
        fmt = node.format
        if (fmt.file_format == 'PNG' and fmt.color_management == 'OVERRIDE'
                and fmt.view_settings.view_transform == 'Raw'
                and fmt.view_settings.gamma == 0):
            fmt.view_settings.gamma = 1.0
            print('Applied identity gamma to', node.label, flush=True)


if bpy.app.version[:2] == (4, 3):
    bpy.app.handlers.render_pre.append(fix_preview_gamma)
