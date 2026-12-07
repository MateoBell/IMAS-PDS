#!/usr/bin/env bash
set -euo pipefail

INPUT_DATA_DIR="${CASE_DIR}/input_data"
mkdir -p "$INPUT_DATA_DIR"

BASE_SHOT="${SHOT%%_*}"

if [ -d "$PDS_REPO/scenarios/${BASE_SHOT}/data/in" ]; then
    echo "Copying input data from $PDS_REPO/scenarios/${BASE_SHOT}/data/in"
    cp -f "$PDS_REPO/scenarios/${BASE_SHOT}/data/in"/*.h5 "$INPUT_DATA_DIR/"
elif [ -d "/home/ITER/belloum/git/pds_06_2026/workflows/nice_torax_torbeam/scenarios/${BASE_SHOT}/tmp/data/${BASE_SHOT}_in" ]; then
    echo "Copying pre-baked coupled input data from pds_06_2026/scenarios/${BASE_SHOT}"
    cp -f "/home/ITER/belloum/git/pds_06_2026/workflows/nice_torax_torbeam/scenarios/${BASE_SHOT}/tmp/data/${BASE_SHOT}_in"/*.h5 "$INPUT_DATA_DIR/"
elif [ -d "/home/ITER/belloum/git/pds_06_2026/workflows/nice_torax_torbeam/mytest/scenarios/${BASE_SHOT}/tmp/data/${BASE_SHOT}_in" ]; then
    echo "Copying pre-baked coupled input data from pds_06_2026/mytest/${BASE_SHOT}"
    cp -f "/home/ITER/belloum/git/pds_06_2026/workflows/nice_torax_torbeam/mytest/scenarios/${BASE_SHOT}/tmp/data/${BASE_SHOT}_in"/*.h5 "$INPUT_DATA_DIR/"
elif [ -d "${SCENARIOS_REPO}/${BASE_SHOT}/data/in" ]; then
    echo "Generating coupled input data from SCENARIOS_REPO"
    python - << 'PYEOF'
import os
import imas

shot = os.environ.get("SHOT", "105099").split("_")[0]
scenarios_repo = os.environ.get("SCENARIOS_REPO", "/work/projects/pds/pds-scenarios")
case_dir = os.environ["CASE_DIR"]
target_dir = f"{case_dir}/input_data"

src_in = f"imas:hdf5?path={scenarios_repo}/{shot}/data/in"
src_md = f"imas:hdf5?path={scenarios_repo}/{shot}/data/in_md"
dst = f"imas:hdf5?path={target_dir}"

db_dst = imas.DBEntry(dst, "w")
with imas.DBEntry(src_in, "r") as db_in:
    for name in ["equilibrium", "core_profiles", "core_sources", "pf_active"]:
        try:
            db_dst.put(db_in.get(name))
        except Exception:
            pass

if os.path.exists(f"{scenarios_repo}/{shot}/data/in_md"):
    with imas.DBEntry(src_md, "r") as db_md:
        for name in ["wall", "pf_passive", "iron_core", "pf_active"]:
            try:
                db_dst.put(db_md.get(name))
            except Exception:
                pass
else:
    with imas.DBEntry(src_in, "r") as db_in:
        for name in ["wall", "pf_passive", "iron_core"]:
            try:
                db_dst.put(db_in.get(name))
            except Exception:
                pass
db_dst.close()
PYEOF
fi

echo "Preprocessed input data materialized at $INPUT_DATA_DIR:"
ls -l "$INPUT_DATA_DIR"

if [ -d "$CASE_DIR/config" ]; then
    if [ ! -f "$CASE_DIR/config/scenario.yaml" ]; then
        cand=$(ls "$CASE_DIR/config/"*scenario*.yaml 2>/dev/null | head -n 1 || true)
        [ -n "$cand" ] && ln -sfn "$(basename "$cand")" "$CASE_DIR/config/scenario.yaml"
    fi
    if [ ! -f "$CASE_DIR/config/ec_waveforms.yaml" ]; then
        cand=$(ls "$CASE_DIR/config/"*ec_waveforms*.yaml 2>/dev/null | head -n 1 || true)
        [ -n "$cand" ] && ln -sfn "$(basename "$cand")" "$CASE_DIR/config/ec_waveforms.yaml"
    fi
fi
