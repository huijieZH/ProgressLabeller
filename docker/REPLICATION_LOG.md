---
venue: IROS
year: 2022
repo: huijieZH__ProgressLabeller
url: https://github.com/huijieZH/ProgressLabeller
commit: 4b3d661
paper: "ProgressLabeller: Visual Data Stream Annotation for Training Object-Centric 3D Perception"
languages: Python (Blender add-on), CUDA (pycuda kernels), C++ (optional pybind11 COLMAP/ORB-SLAM extensions)
ros: none
upstream_docker: Dockerfile broken (Miniconda-latest installer needs GLIBC 2.28 on Ubuntu 18.04; Blender mirror ~17 min; cudagl 10.1 base has no nvcc for pycuda and no sm_86 support)
replication_files: docker/Dockerfile.demo, docker/demo/run_demo.sh, docker/demo/fetch_demo_subset.py, docker/demo/blender_addon_check.py, docker/demo/kf_recon_eval.py, docker/demo/check_export.py
base_image: nvidia/cuda:11.8.0-devel-ubuntu20.04
gpu_required: "yes"
data: "downloaded (subset of the authors' 2.96 GB demo zip read with HTTP range requests: 9 object models, recon/, 150 RGB-D frame pairs, ~290 MB)"
demo: Blender 2.92 add-on loads the demo workspace (9 transparent objects at the authors' labelled poses, cameras, point cloud); pycuda KinectFusion on 150 frames vs the shipped ORB-SLAM3 trajectory; offline BOP label export (masks, scene_gt) for 50 frames
run_command: docker build --progress=plain -f docker/Dockerfile.demo -t osrr/huijiezh__progresslabeller:demo . && docker run --rm --name osrr_progresslabeller --gpus all -e NVIDIA_DRIVER_CAPABILITIES=all -v /path/to/cache:/data osrr/huijiezh__progresslabeller:demo
result: success
result_detail: "Add-on registered in Blender 2.92, 9/9 models + 12 cameras + point cloud loaded; KinectFusion 150 frames on RTX 3090, 0 ICP failures, ATE-RMSE 0.9 cm over 1.10 m vs ORB-SLAM3, 59k fused points; BOP export 50 frames, 450 masks, mean visib_fract 0.85, masks align with the glassware; RESULT: PASS"
fixes: new image on CUDA 11.8 devel instead of cudagl 10.1 (no nvcc, no sm_86); Blender 2.92 from download.blender.org; CPython 3.7.7 headers copied into Blender's Python; deps pinned to last py3.7 releases (numpy 1.21.6, open3d 0.17, pycuda 2022.1, scikit-image 0.18.3, numba 0.56.4); pyglet<2 (pyglet 2 needs py3.8); PyOpenGL 3.1.7 over pyrender's 3.1.0 pin for EGL; NVIDIA EGL vendor json; SSL_CERT_FILE for Blender's Python; Blender step run in UI mode under Xvfb because the add-on's point-cloud drawing uses the gpu module, which -b disables; range-request fetcher so the 2.96 GB zip is not fully downloaded
image_size: 10.7 GB
build_minutes: 12
work_minutes: 85
date: "2026-12-04"
---

## Summary

ProgressLabeller is a Blender 2.92 add-on for annotating 6D object poses on RGB-D streams, including transparent objects. You reconstruct the camera trajectory (KinectFusion in pycuda, COLMAP or ORB-SLAM2/3), align the object meshes by hand against several views, then propagate the poses to every frame and render masks and poses (BOP, YCB-V or ProgressLabeller format).

The interactive alignment step needs a person in the GUI and cannot be run headless. The replication therefore runs every other part of the pipeline, on the authors' demo dataset (9 glass and plastic objects on a table) and its shipped human labels (`label_pose.yaml`):

1. **Blender add-on:** registers in Blender 2.92 and builds the workspace: the 9 models at their labelled poses, the reconstruction cameras and the point cloud. It saves a `.blend` that can be opened in the GUI.
2. **KinectFusion (GPU):** the repo's pycuda KinectFusion runs on 150 frames. Its trajectory matches the dataset's ORB-SLAM3 trajectory to 0.9 cm ATE-RMSE over a 1.1 m path.
3. **Label export:** the offline exporter (`offline/main.py`) writes BOP-format labels for 50 frames. The frame-0 overlay (`<cache>/run/overlay_000000.png`) shows the visible masks on all 9 objects.

The upstream Dockerfile does not build.

## Repository

- `__init__.py`, `registeration/`, `file/`, `operators/`, `panel/`: the Blender add-on (operators, panels, import and export).
- `kernel/`: the core code.
  - `kf_pycuda/`: TSDF fusion, ray casting and ICP. pycuda compiles the CUDA kernels at runtime with nvcc.
  - `colmap/`, `orb_slam/`, `orb_slam3/`: optional pybind11 extensions that need external builds.
  - `loader.py`, `reconstruction.py`: workspace loading and the reconstruction entry points.
- `offline/`: batch export that runs without Blender (`main.py config outdir BOP|YCBV|ProgressLabeller`), rendering with pyrender on EGL.
- `docker/Dockerfile`: upstream, auto-generated.
- Demo dataset: Dropbox `progresslabellerdemo.zip`, 2.96 GB. It holds 1705 RGB and 2740 depth frames at 1280x720, the models, and `recon/`: an ORB-SLAM3 `campose.txt` (1694 poses), `fused.ply` and `label_pose.yaml`. The paper's 120K-image multi-camera YCB dataset (Google Drive) was not used.

## Steps

1. **Upstream `docker/Dockerfile`** (`nvidia/cudagl:10.1-base-ubuntu18.04`):
   - The Blender 2.92 download from mirror.clarkson.edu ran at about 20 KB/s and took about 17 min.
   - The build then failed at Miniconda: `Installer requires GLIBC >=2.28, but system has 2.27.`
   - Even with that fixed, the image would not work: the base image has no nvcc (pycuda compiles its kernels at runtime), CUDA 10.1 cannot target the RTX 3090 (sm_86), and the Dockerfile `git clone`s the repo instead of using the checkout.
2. **Demo data.** The zip is 2.96 GB, over the 2 GB budget, and Dropbox accepts byte ranges. `fetch_demo_subset.py` wraps HTTP range reads in a seekable file for `zipfile` and extracts only the models, `recon/` and the first N frame pairs listed in `campose.txt`. With N = 150 that is about 290 MB, in about 6 min. The full zip was downloaded once to the scratch dir only to inspect it.
3. **`docker/Dockerfile.demo`:**
   - Base `nvidia/cuda:11.8.0-devel-ubuntu20.04` with Blender 2.92.0 from download.blender.org; the add-on dependencies go into Blender's bundled Python 3.7.7, as the README describes.
   - Build errors and fixes:
     - pip: `pyrender 0.1.45 depends on PyOpenGL==3.1.0` conflicted with my pin. Installed pyrender first, then PyOpenGL 3.1.7 with `--no-deps`, because 3.1.0 has broken EGL support.
     - `pycuda==2022.2.2 Requires-Python ~=3.8`: pinned pycuda 2022.1. It built against the Python 3.7.7 headers copied into Blender's include dir.
4. **First run, Blender import:** `Exception: pyglet 2.0.10 requires Python 3.8 or newer`. Pinned pyglet 1.5.27 and added libopengl0.
5. **Blender in background mode:** `SystemError: GPU functions for drawing are not available in background mode` (`kernel/ply_importer/draw_manager.py`, point-cloud draw handler). The Blender step now runs Blender with its normal UI under `xvfb-run` (Mesa llvmpipe GLX), and the script quits Blender itself.
6. **Small run** (30 KinectFusion frames, 10 export frames) passed. KinectFusion gave ATE 0.8 cm over 0.18 m, and the overlay image confirmed that the masks sit on the transparent objects.
7. **Default run with network fetch:** `CERTIFICATE_VERIFY_FAILED`, because Blender's Python has no CA bundle. Set `SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt`. The default run then passed: 8m14s including the fetch, and 1m45s when the data is cached.

## Result

```
[demo] GPU: NVIDIA GeForce RTX 3090, 24576 MiB
[fetch] done: 37 model/recon files, 150 frames -> /data
[demo] labelled object instances in label_pose.yaml: 9
[demo] step 1: Blender add-on (UI mode on Xvfb)
[blender] import_data.configuration -> {'FINISHED'}
[blender] models loaded: 9 ['demo:bottle_2.instance001', 'demo:bottle_5.instance001', 'demo:container_1.instance001', ...]
[blender] SUMMARY models=9 cameras=12 pointclouds=1 saved=/data/run/demo.blend
[demo] step 2: KinectFusion reconstruction on 150 frames (GPU)
[kf] {"frames": 150, "seconds": 65.2, "fps": 2.3, "icp_failures": 0, "fused_points": 59250, "ref_path_length_m": 1.099, "ate_rmse_m": 0.0092, "trans_err_max_m": 0.0159, "rot_err_mean_deg": 0.485, "rot_err_max_deg": 1.053}
[demo] KinectFusion: 150 frames at 2.3 fps, ATE-RMSE vs ORB-SLAM3 0.9 cm over 1.099 m, rot err mean 0.485 deg, 59250 fused points -> OK
[demo] step 3: offline label export (BOP) for 50 frames
[export] {"frames": 50, "rgb": 50, "masks": 450, "annotated_instances": 450, "frames_with_objects": 50, "objects_labelled": 9, "mean_visib_fract": 0.845, "mean_px_visib": 3818, "cameras": 50}
[export] CHECK OK
[demo] RESULT: PASS
```

On the RTX 3090, KinectFusion runs at 3-4.4 frames/s once the pycuda kernels have compiled. The first frame takes about 10 s while nvcc builds them.

## How to reproduce

```bash
git clone -b osrr-replication https://github.com/OpenSourceRoboticsRepos/huijieZH__ProgressLabeller.git
cd huijieZH__ProgressLabeller
docker build --progress=plain -f docker/Dockerfile.demo -t osrr/huijiezh__progresslabeller:demo .
docker run --rm --name osrr_progresslabeller --gpus all -e NVIDIA_DRIVER_CAPABILITIES=all \
  -v /path/to/cache:/data osrr/huijiezh__progresslabeller:demo
# options: -e DEMO_FRAMES=30 -e DEMO_RENDER_FRAMES=10 -e DEMO_FORMAT=YCBV
#          -e DEMO_ZIP=/zip/demo.zip -v /path/progresslabellerdemo.zip:/zip/demo.zip:ro  (local full zip)
```

The outputs land in `<cache>/run/`: `demo.blend`, `kf/{campose.txt,fused.ply,kf_eval.json}`, `out_BOP/` and `overlay_000000.png`. To open the GUI on a host X server, add `-e DISPLAY -v /tmp/.X11-unix:/tmp/.X11-unix` and run `blender --python /ProgressLabeller/__init__.py`.

## Limitations / notes

- **Manual alignment not exercised:** the paper's core contribution, interactive multi-view silhouette alignment of the meshes in Blender, needs a person. The demo uses the authors' saved labels (`label_pose.yaml`) for the export.
- **Pass checks:**
  - The KinectFusion check is against ORB-SLAM3 poses (the dataset's own reconstruction), not ground truth. Thresholds: ATE < 5 cm and no ICP failures.
  - The export check covers file and annotation consistency, plus a visual check of the overlay. The paper's annotation-accuracy or downstream pose-estimator numbers are not reproduced.
- **COLMAP and ORB-SLAM2/3 back-ends:** not built. They need external forks and pybind11 extensions, and they are optional in the README.
- **GPU:** required. pycuda KinectFusion needs CUDA, and pyrender uses NVIDIA EGL. No CPU path exists for KinectFusion. The offline export alone could run on CPU with OSMesa, but this was not tried.
- **Image size:** 10.7 GB, mostly the CUDA devel base and Blender.
- **Cleanup:** the upstream build failed, so no image was left from it.
