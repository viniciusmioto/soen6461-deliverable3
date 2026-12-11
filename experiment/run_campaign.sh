#!/usr/bin/env bash
# Run a campaign:
#   run_campaign.sh <name> <runs_per_generator> <seed> <cooldown_s> <baseline_s> [--require-pinned]
# Preflight, idle baseline, the runs of both generators in a random order (fixed seed) with a
# cool-down after each run, idle baseline. Output: ~/soen6461-d3/campaigns/<name>/
set -uo pipefail
TAG=$1; N=$2; SEED=$3; COOL=$4; BASE=$5; PIN=${6:-}
H=~/soen6461-d3; DIR=$H/campaigns/$TAG
[ -e "$DIR" ] && { echo "$DIR exists; refusing to overwrite" >&2; exit 2; }
mkdir -p "$DIR"; exec > >(tee -a "$DIR/campaign.log") 2>&1
echo "campaign $TAG  N=$N/variant seed=$SEED cooldown=${COOL}s baseline=${BASE}s K=${D3_K:-300} heap=${D3_HEAP:-2g}  $(date -Is)"
echo "ptidej commit: $(git -C $H/ptidej-Ptidej rev-parse HEAD)"
bash $H/experiment/preflight.sh $PIN || { echo "preflight failed; aborting"; exit 1; }
bash $H/experiment/cpu_pin.sh status > "$DIR/cpu_state_start.txt"
python3 - "$N" "$SEED" > "$DIR/order.txt" <<'P'
import random, sys
n, seed = int(sys.argv[1]), int(sys.argv[2])
order = ["original"] * n + ["alternative"] * n
random.Random(seed).shuffle(order)
print("\n".join(order))
P
echo "order: $(tr '\n' ' ' < "$DIR/order.txt")"
idle() { local s=$(date +%s%N); sleep "$1"; echo "$2,$s,$(date +%s%N)" >> "$DIR/baselines.csv"; echo "[$(date +%T)] idle baseline $2 (${1}s) done"; }
echo "label,start_epoch_ns,end_epoch_ns" > "$DIR/baselines.csv"
idle "$BASE" before
i=0; FAILS=0
while read -r V; do
  i=$((i+1)); RUN=$(printf '%02d' $i)
  bash $H/experiment/run_one.sh "$DIR" "$V" "$RUN" || FAILS=$((FAILS+1))
  sleep "$COOL"
done < "$DIR/order.txt"
idle "$BASE" after
bash $H/experiment/cpu_pin.sh status > "$DIR/cpu_state_end.txt"
echo "campaign $TAG done $(date -Is): $i runs, $FAILS failed"
