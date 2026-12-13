#!/usr/bin/env bash
# run_fleet.sh — concurrency-limited LTspice batch runner (Wine or Windows).
#
#   ./run_fleet.sh <run_dir> <maxpar> [deck ...]
#   ./run_fleet.sh ../run 2 ../decks/bfdac_abl_*.cir
#   ./run_fleet.sh ../run 8 ../decks/bfdac_cosim133t0{2..9}.cir ../decks/bfdac_cosim133t1{0..5}.cir
#
# Each deck is copied into <run_dir> (if not already there), then run with
#   wine LTspice.exe -b <deck>           (Wine/Linux)
#   LTspice -b <deck>                    (native)
# .raw/.log land next to the deck in <run_dir>. Requires pwl*/ stimulus dirs
# to already exist in <run_dir> (demout_to_pwl.py -out <run_dir>).
#
# LTSPICE env var overrides the binary path:
#   LTSPICE="wine /opt/ltspice/LTspice.exe" ./run_fleet.sh ../run 2

set -u
RUN_DIR="${1:?usage: run_fleet.sh <run_dir> <maxpar> [deck ...]}"
MAXPAR="${2:?maxpar required}"
shift 2

LTSPICE="${LTSPICE:-wine LTspice.exe}"

run_one() {
    local deck="$1"
    local base
    base="$(basename "$deck")"
    cp -n "$deck" "$RUN_DIR/" 2>/dev/null || true
    ( cd "$RUN_DIR" && $LTSPICE -b "$base" ) > "$RUN_DIR/${base%.cir}.stdout" 2>&1
    echo "[done] $base  $(date +%H:%M:%S)"
}

for deck in "$@"; do
    while [ "$(jobs -rp | wc -l)" -ge "$MAXPAR" ]; do wait -n; done
    run_one "$deck" &
    echo "[launch] $(basename "$deck")  $(date +%H:%M:%S)"
done
wait
echo "fleet complete"
