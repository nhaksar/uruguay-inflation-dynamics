#!/usr/bin/env bash
# Run all DSGE estimations in parallel; each writes output/dsge/<tag>/run.log and dynare_results.mat.
set -u
cd "$(dirname "$0")"
run() {  # tag model data macros
  mkdir -p "../output/dsge/$1" "build/$1"  # run_model.m's mkdir races when four runs create build/ at once
  octave --no-gui --quiet --eval "run_model('$2','$1','$3','$4')" > "../output/dsge/$1/run.log" 2>&1
  echo "$1 exit=$?" >> ../output/dsge/run_status.txt
}
: > ../output/dsge/run_status.txt
run basal_taylor basal observables_tbill.m "-DRULE=1 -DRATE=1 -DMODE=2" &
run basal_mccallum basal observables_tbill.m "-DRULE=2 -DRATE=1 -DMODE=2" &
run basal_taylor_splice basal observables_splice.m "-DRULE=1 -DRATE=2 -DMODE=2" &
run gm gm observables_tbill.m "-DMODE=2" &
wait
grep -c "exit=0" ../output/dsge/run_status.txt | grep -q '^4$' || { cat ../output/dsge/run_status.txt; exit 1; }
