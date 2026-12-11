#!/bin/bash
# Cross-validation phase: 3 libraries x 2 training weeks, 4 searches at a time.
cd /home/coder/pypsa-eur
B=8
jobs=( "optuna 2025-01-06" "nevergrad 2025-01-06" "scipy 2025-01-06" "optuna 2025-06-23" "nevergrad 2025-06-23" "scipy 2025-06-23" )
run() { set -- $1; pixi run python workshop/calib_search/run_stream.py $1 $2 $B 1 > workshop/calib_search/logs/$1_$2.log 2>&1; }
export -f run; export B
printf '%s\n' "${jobs[@]}" | xargs -P 4 -I{} bash -c 'run "{}"'
echo CV-DONE
