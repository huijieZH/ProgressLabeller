#!/bin/bash
# Headless ProgressLabeller demo (see docker/Dockerfile.demo header). Prints [demo] RESULT: PASS|FAIL.
set -u
DATA=${DATA:-/data}
N_KF=${DEMO_FRAMES:-150}          # frames for KinectFusion reconstruction
N_RENDER=${DEMO_RENDER_FRAMES:-50} # frames for label export
FORMAT=${DEMO_FORMAT:-BOP}
N_FETCH=$(( N_KF > N_RENDER ? N_KF : N_RENDER ))
D=/ProgressLabeller/docker/demo
PY=${BLENDERPY}
ROOT=$DATA/progresslabellerdemo
RUN=$DATA/run
fail() { echo "[demo] $*"; echo "[demo] RESULT: FAIL"; exit 1; }

echo "[demo] GPU: $(nvidia-smi --query-gpu=name,memory.total --format=csv,noheader 2>/dev/null || echo none)"
# --- 0. data: subset of progresslabellerdemo.zip via HTTP range requests (cached in $DATA) ----
have=$(ls $ROOT/demodataset/rgb 2>/dev/null | wc -l)
if [ "$have" -lt "$N_FETCH" ]; then
  echo "[demo] fetching models + recon + $N_FETCH frame pairs of the demo dataset ..."
  $PY $D/fetch_demo_subset.py $DATA $N_FETCH ${DEMO_ZIP:-} || fail "dataset fetch failed"
fi
rm -rf $RUN && mkdir -p $RUN
# configuration with local paths; recon dir = label_pose.yaml + reference campose of the first
# N_RENDER frames (the export renders every camera listed in campose.txt)
mkdir -p $RUN/recon
cp $ROOT/demodataset/recon/label_pose.yaml $ROOT/demodataset/recon/fused.ply $RUN/recon/
awk -v n=$N_RENDER 'BEGIN{c=0} /^[0-9]/{if(c<n){print;c++}; next} {print}' \
    $ROOT/demodataset/recon/campose.txt > $RUN/recon/campose.txt
$PY - "$ROOT" "$RUN" <<'PYEOF'
import json, sys
root, run = sys.argv[1], sys.argv[2]
c = json.load(open(f"{root}/demodataset/configuration.json"))
c["environment"] = {"modelsrc": f"{root}/model", "reconstructionsrc": f"{run}/recon",
                    "datasrc": f"{root}/demodataset"}
json.dump(c, open(f"{run}/configuration.json", "w"), indent=1)
PYEOF
N_OBJ=$(grep -c "^[A-Za-z_0-9]*\.instance" $RUN/recon/label_pose.yaml)
echo "[demo] labelled object instances in label_pose.yaml: $N_OBJ"

# --- 1. Blender 2.92 add-on --------------------------------------------------------------------
# The add-on draws the point cloud with Blender's gpu module, which is unavailable with -b, so
# Blender runs with its normal UI on a virtual X server (Xvfb + Mesa llvmpipe) and quits.
echo "[demo] step 1: Blender add-on (UI mode on Xvfb)"
xvfb-run -a -s "-screen 0 1600x1000x24" blender --python-exit-code 1 --python $D/blender_addon_check.py -- $RUN/configuration.json $RUN/demo.blend \
    > $RUN/blender.log 2>&1 || { tail -30 $RUN/blender.log; fail "blender step failed"; }
grep "^\[blender\]" $RUN/blender.log | cut -c1-400
grep -q "SUMMARY models=$N_OBJ " $RUN/blender.log || fail "blender did not load all $N_OBJ models"

# --- 2. KinectFusion (pycuda, GPU) -------------------------------------------------------------
echo "[demo] step 2: KinectFusion reconstruction on $N_KF frames (GPU)"
cd /ProgressLabeller
$PY $D/kf_recon_eval.py $ROOT/demodataset $RUN/kf $N_KF 2>&1 | tr "\r" "\n" | grep -v "it/s\]$\|s/it\]$\|^ *$\|FutureWarning\|marching_cubes_classic" | tail -12
[ -f $RUN/kf/kf_eval.json ] || fail "KinectFusion step failed"
$PY - $RUN/kf/kf_eval.json <<'PYEOF' || fail "KinectFusion trajectory too far from reference"
import json, sys
r = json.load(open(sys.argv[1]))
ok = r["icp_failures"] == 0 and r["fused_points"] > 10000 and r["ate_rmse_m"] < 0.05
print(f"[demo] KinectFusion: {r['frames']} frames at {r['fps']} fps, ATE-RMSE vs ORB-SLAM3 "
      f"{r['ate_rmse_m']*100:.1f} cm over {r['ref_path_length_m']} m, rot err mean "
      f"{r['rot_err_mean_deg']} deg, {r['fused_points']} fused points -> {'OK' if ok else 'BAD'}")
sys.exit(0 if ok else 1)
PYEOF

# --- 3. offline label generation (offline/main.py) ---------------------------------------------
echo "[demo] step 3: offline label export ($FORMAT) for $N_RENDER frames"
$PY offline/main.py $RUN/configuration.json $RUN/out_$FORMAT $FORMAT 2>&1 | tr "\r" "\n" | grep -v "it/s\]$\|s/it\]$\|^ *$" | tail -5
if [ "$FORMAT" = BOP ]; then
  $PY $D/check_export.py $RUN/out_BOP $N_RENDER $N_OBJ || fail "BOP export check failed"
else
  n=$(ls -R $RUN/out_$FORMAT | wc -l); echo "[demo] $FORMAT export: $n entries"; [ $n -gt $N_RENDER ] || fail "export empty"
fi
echo "[demo] outputs in $RUN (demo.blend, kf/, out_$FORMAT/, overlay_000000.png)"
echo "[demo] RESULT: PASS"
