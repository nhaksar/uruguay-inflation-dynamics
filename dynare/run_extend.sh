#!/bin/bash
# Stage 2 of the Basal et al. estimations: continue both 100,000-draw chains by EXTRA draws using the
# covariance of the first-stage draws as the proposal (MODE=3: load_mh_file + use_mh_covariance_matrix),
# then keep only the extension (mh_drop = 100000 / (100000 + EXTRA)). Priors and model are unchanged.
# Usage: run_extend.sh [tag ...]   (default: all three Basal variants)
set -u
cd "$(dirname "$0")"
EXTRA=150000
DROP=$(python3 -c "print(round(100000 / (100000 + $EXTRA), 4))")
if [ $# -gt 0 ]; then tags=("$@"); else tags=(basal_taylor basal_mccallum basal_taylor_splice); fi
macros_for() {
  case "$1" in
    basal_taylor) echo "-DRULE=1 -DRATE=1" ;;
    basal_mccallum) echo "-DRULE=2 -DRATE=1" ;;
    basal_taylor_splice) echo "-DRULE=1 -DRATE=2" ;;
  esac
}
data_for() { [ "$1" = basal_taylor_splice ] && echo observables_splice.m || echo observables_tbill.m; }
for tag in "${tags[@]}"; do
  (
    octave --no-gui --quiet --eval \
      "run_model('basal','$tag','$(data_for "$tag")','$(macros_for "$tag") -DMODE=3 -DMH_DRAWS=$EXTRA -DMH_DROP=$DROP')" \
      > "../output/dsge/$tag/run_extend.log" 2>&1
    echo "exit=$?" > "../output/dsge/$tag/extend_status.txt"
  ) &
done
wait
failed=0
for tag in "${tags[@]}"; do
  grep -q "exit=0" "../output/dsge/$tag/extend_status.txt" || { echo "$tag: extension failed"; failed=1; }
done
exit $failed
