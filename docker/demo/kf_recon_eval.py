"""Step 2 of the demo: ProgressLabeller's KinectFusion reconstruction (kernel/reconstruction.py,
pycuda TSDF fusion + ray-casting + open3d ICP on the GPU) on the first N frames of the demo
sequence, then compare its camera trajectory with the reference trajectory shipped with the
dataset (ORB-SLAM3 RGB-D, recon/campose.txt).

usage: python kf_recon_eval.py <dataset_dir> <out_dir> <n_frames>
"""
import os, sys, json, time
import numpy as np
sys.path.insert(0, "/ProgressLabeller")
from kernel.reconstruction import KinectfusionRecon
from kernel.geometry import _pose2Rotation


def read_campose(path):
    poses = {}
    for l in open(path):
        d = l.split()
        if d and d[0].isnumeric():
            poses[d[-1]] = _pose2Rotation([[float(d[5]), float(d[6]), float(d[7])],
                                           [float(d[1]), float(d[2]), float(d[3]), float(d[4])]])
    return poses


def main():
    ds, out, n = sys.argv[1], sys.argv[2], int(sys.argv[3])
    cfg = json.load(open(os.path.join(ds, "configuration.json")))
    ref = read_campose(os.path.join(ds, "recon", "campose.txt"))
    frames = [f for f in sorted(os.listdir(os.path.join(ds, "rgb"))) if f in ref][:n]
    K = cfg["camera"]["intrinsic"]
    os.makedirs(out, exist_ok=True)
    t0 = time.time()
    KinectfusionRecon(data_folder=ds, save_folder=out, prefix_list=[f[:-4] for f in frames],
                      resX=cfg["camera"]["resolution"][0], resY=cfg["camera"]["resolution"][1],
                      fx=K[0][0], fy=K[1][1], cx=K[0][2], cy=K[1][2],
                      tsdf_voxel_size=0.0025, tsdf_trunc_margin=0.015, pcd_voxel_size=0.005,
                      depth_scale=cfg["data"]["depth_scale"], depth_ignore=1.5,
                      DISPLAY=False, frame_per_display=1000)
    dt = time.time() - t0
    est = read_campose(os.path.join(out, "campose.txt"))
    n_fail = sum(np.allclose(est[f], np.eye(4)) for f in frames[1:])
    # express both trajectories relative to their first camera, then compare frame by frame
    e0, r0 = np.linalg.inv(est[frames[0]]), np.linalg.inv(ref[frames[0]])
    terr, rerr, path = [], [], 0.0
    prev = None
    for f in frames:
        E, R = e0 @ est[f], r0 @ ref[f]
        terr.append(np.linalg.norm(E[:3, 3] - R[:3, 3]))
        c = np.clip((np.trace(E[:3, :3].T @ R[:3, :3]) - 1) / 2, -1, 1)
        rerr.append(np.degrees(np.arccos(c)))
        if prev is not None:
            path += np.linalg.norm(R[:3, 3] - prev)
        prev = R[:3, 3]
    terr, rerr = np.array(terr), np.array(rerr)
    import open3d as o3d
    pc = o3d.io.read_point_cloud(os.path.join(out, "fused.ply"))
    res = dict(frames=len(frames), seconds=round(dt, 1), fps=round(len(frames) / dt, 2),
               icp_failures=int(n_fail), fused_points=len(pc.points),
               ref_path_length_m=round(path, 3),
               ate_rmse_m=round(float(np.sqrt((terr ** 2).mean())), 4),
               trans_err_max_m=round(float(terr.max()), 4),
               rot_err_mean_deg=round(float(rerr.mean()), 3), rot_err_max_deg=round(float(rerr.max()), 3))
    print("[kf] " + json.dumps(res), flush=True)
    json.dump(res, open(os.path.join(out, "kf_eval.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
