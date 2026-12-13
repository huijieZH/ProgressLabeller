"""Step 3 check: validate the BOP-format labels written by offline/main.py and save an overlay
(rgb + visible masks of all labelled objects) for frame 0.
usage: python check_export.py <bop_out_dir> <n_frames_expected> <n_objects_labelled>"""
import os, sys, json
import numpy as np
from PIL import Image

out, n_exp, n_obj = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
gt = json.load(open(os.path.join(out, "scene_gt.json")))
info = json.load(open(os.path.join(out, "scene_gt_info.json")))
cam = json.load(open(os.path.join(out, "scene_camera.json")))
n_rgb = len(os.listdir(os.path.join(out, "rgb")))
n_mask = len(os.listdir(os.path.join(out, "mask_visib")))
inst = sum(len(v) for v in gt.values())
vis = [i["visib_fract"] for v in info.values() for i in v]
px = [i["px_count_visib"] for v in info.values() for i in v]
frames_with_obj = sum(1 for v in gt.values() if len(v) > 0)
res = dict(frames=len(gt), rgb=n_rgb, masks=n_mask, annotated_instances=inst,
           frames_with_objects=frames_with_obj, objects_labelled=n_obj,
           mean_visib_fract=round(float(np.mean(vis)), 3) if vis else 0,
           mean_px_visib=int(np.mean(px)) if px else 0, cameras=len(cam))
print("[export] " + json.dumps(res), flush=True)

rgb = np.array(Image.open(os.path.join(out, "rgb", "000000.png")).convert("RGB")).astype(float)
rng = np.random.RandomState(0)
for k in range(n_obj):
    p = os.path.join(out, "mask_visib", f"000000_{k:06d}.png")
    if os.path.exists(p):
        m = np.array(Image.open(p)) > 0
        rgb[m] = 0.45 * rgb[m] + 0.55 * rng.randint(60, 255, 3)
Image.fromarray(rgb.astype(np.uint8)).save(os.path.join(os.path.dirname(out), "overlay_000000.png"))

ok = (len(gt) == n_exp == n_rgb and n_mask == n_exp * n_obj and frames_with_obj == n_exp
      and inst >= n_exp and np.mean(px) > 100)
print("[export] CHECK", "OK" if ok else "BAD")
sys.exit(0 if ok else 1)
