#!/usr/bin/env bash
# Run the DSGE estimations in parallel; each writes output/dsge/<tag>/run.log and dynare_results.mat.
# Usage: run_all.sh [tag ...]   (default: all four variants; e.g. only the Basal ones after a basal.mod change)
set -u
cd "$(dirname "$0")"
run() {  # tag model data macros
  mkdir -p "../output/dsge/$1" "build/$1"  # run_model.m's mkdir races when four runs create build/ at once
  octave --no-gui --quiet --eval "run_model('$2','$1','$3','$4')" > "../output/dsge/$1/run.log" 2>&1
  echo "$1 exit=$?" >> ../output/dsge/run_status.txt
}
spec_for() {  # model data macros, per tag
  case "$1" in
    basal_taylor) echo "basal observables_tbill.m -DRULE=1_-DRATE=1_-DMODE=2" ;;
    basal_mccallum) echo "basal observables_tbill.m -DRULE=2_-DRATE=1_-DMODE=2" ;;
    basal_taylor_splice) echo "basal observables_splice.m -DRULE=1_-DRATE=2_-DMODE=2" ;;
    gm) echo "gm observables_tbill.m -DMODE=2" ;;
    *) echo "unknown variant: $1" >&2; return 1 ;;
  esac
}
if [ $# -gt 0 ]; then tags=("$@"); else tags=(basal_taylor basal_mccallum basal_taylor_splice gm); fi
: > ../output/dsge/run_status.txt
for tag in "${tags[@]}"; do
  spec=$(spec_for "$tag") || exit 1
  read -r model data macros <<< "$spec"
  run "$tag" "$model" "$data" "${macros//_/ }" &
done
wait
grep -c "exit=0" ../output/dsge/run_status.txt | grep -q "^${#tags[@]}\$" || { cat ../output/dsge/run_status.txt; exit 1; }
