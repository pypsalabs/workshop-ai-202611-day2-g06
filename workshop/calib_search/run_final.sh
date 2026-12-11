#!/bin/bash
# Final phase: validation of the CV winners on the other week, and a fit on
# both weeks with the given libraries (2 processes per job, max 4 in total).
# usage: run_final.sh <budget> <lib> [<lib>]
cd /home/coder/pypsa-eur
B=$1; shift
pixi run python workshop/calib_search/validate.py > workshop/calib_search/logs/validate.log 2>&1 &
pixi run python workshop/calib_search/run_stream.py $1 both $B 1 > workshop/calib_search/logs/$1_both.log 2>&1
wait
if [ -n "$2" ]; then
  pixi run python workshop/calib_search/run_stream.py $2 both $B 2 > workshop/calib_search/logs/$2_both.log 2>&1
fi
echo FINAL-DONE
