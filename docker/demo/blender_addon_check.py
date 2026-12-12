"""Step 1 of the demo, run inside Blender 2.92 (UI mode on Xvfb; -b lacks the gpu module):
  xvfb-run blender --python-exit-code 1 --python blender_addon_check.py -- <configuration.json> <out.blend>
Registers the ProgressLabeller add-on (as `blender --python __init__.py` does), creates the
workspace from the configuration file (import_data.configuration operator), loads the object
models at their labelled poses (recon/label_pose.yaml) and the reconstruction (cameras + fused
point cloud), prints a summary and saves a .blend that can be opened in the GUI."""
import sys, os
import bpy
sys.path.insert(0, "/ProgressLabeller")
argv = sys.argv[sys.argv.index("--") + 1:]
cfg, out_blend = argv[0], argv[1]

import importlib.util
spec = importlib.util.spec_from_file_location("ProgressLabeller", "/ProgressLabeller/__init__.py")
addon = importlib.util.module_from_spec(spec)
spec.loader.exec_module(addon)
addon.register()
ops = [o for o in dir(bpy.ops.import_data)] + [o for o in dir(bpy.ops.export_data)] + \
      [o for o in dir(bpy.ops.reconstruction)] + [o for o in dir(bpy.ops.object_property)]
print("[blender] add-on registered, operators:", len(ops), sorted(ops))

r = bpy.ops.import_data.configuration(filepath=cfg)
print("[blender] import_data.configuration ->", r)
config = bpy.context.scene.configuration[0]
print("[blender] workspace:", config.projectname, "modelsrc:", config.modelsrc)

from kernel.loader import load_model_from_pose, load_reconstruction_result
load_model_from_pose(os.path.join(config.reconstructionsrc, "label_pose.yaml"), 0)
load_reconstruction_result(filepath=config.reconstructionsrc, pointcloudscale=1.0,
                           datasrc=config.datasrc, config_id=0, camera_display_scale=0.01,
                           IMPORT_RATIO=0.2, CAMPOSE_INVERSE=False)
models = [o.name for o in bpy.data.objects if o.get("type") == "model"]
cams = [o for o in bpy.data.objects if o.type == "CAMERA"]
pcs = [o.name for o in bpy.data.objects if o.get("type") == "reconstruction"]
print(f"[blender] models loaded: {len(models)} {sorted(models)}")
print(f"[blender] cameras: {len(cams)}, point clouds: {pcs}")
bpy.ops.wm.save_as_mainfile(filepath=out_blend)
print(f"[blender] SUMMARY models={len(models)} cameras={len(cams)} pointclouds={len(pcs)} saved={out_blend}")
if not bpy.app.background:
    bpy.ops.wm.quit_blender()
