"""Builds the gallery's sculpted, textured props and exports them as glTF.

Run from the frontend folder with `npm run build:models` (set BLENDER to the
Blender binary if it is not in /Applications), or directly:
  blender -b --factory-startup --python blender/build_models.py -- public/models

Name sets after the folder to build only those, e.g. `-- public/models corridor`.

Each model is modelled in code (gallery.py, corridor.py, garden.py, festival.py), given layered
source materials (materials.py: CC0 scans from Poly Haven plus procedural
wear, grime and moss, downloaded once into blender/.cache), and baked with
Cycles into its own texture set: color with ambient occlusion,
metallic-roughness and a tangent-space normal map (see lib.bake_set).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT_DIR = os.path.abspath(ARGS[0] if ARGS else "public/models")

bpy.ops.wm.read_factory_settings(use_empty=True)

import corridor  # noqa: E402
import festival  # noqa: E402
import gallery  # noqa: E402
import garden  # noqa: E402
from lib import export  # noqa: E402

# which files to build; all of them unless named after the output folder
SETS = {
    "gallery-props": gallery.build_all,
    "corridor": corridor.build_web_kit,
    "garden": garden.build_all,
    "festival-props": festival.build_all,
}
CHOSEN = ARGS[1:] or list(SETS)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    for name in CHOSEN:
        objects = SETS[name]()
        export(os.path.join(OUT_DIR, f"{name}.glb"), objects)
        # keep finished sets out of the next set's bakes and export
        for obj in objects:
            obj.hide_render = True
            obj.hide_set(True)


main()
