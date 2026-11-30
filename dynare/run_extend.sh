#!/bin/bash
# Stage 2 of the Basal et al. estimations. Each first-stage chain (100,000 draws) is extended by EXTRA
# draws using the covariance of the first-stage draws as the proposal (Dynare load_mh_file +
# use_mh_covariance_matrix). Priors, model and data are unchanged.
#
# Every chain runs in its own Octave process: Dynare's parallel toolbox does not work under Octave 11
# (it probes localhost over ssh and calls the removed default_save_options), so each chain is split into
# its own build directory (split_chain.m), extended there (MODE=3, NBLOCKS=1, no posterior analysis),
# merged back (merge_chains.m), and the posterior analysis runs once over both chains (MODE=4), keeping
# only the extension draws (mh_drop = 100000 / (100000 + EXTRA)).
# Usage: run_extend.sh [tag ...]   (default: all three Basal variants)
set -u
cd "$(dirname "$0")"
EXTRA=150000
DROP=$(python3 -c "print(round(100000 / (100000 + $EXTRA), 4))")
if [ $# -gt 0 ]; then tags=("$@"); else tags=(basal_taylor basal_mccallum basal_taylor_splice); fi
OCT="octave --no-gui --quiet --eval"

macros_for() {
  case "$1" in
    basal_taylor) echo "-DRULE=1 -DRATE=1" ;;
    basal_mccallum) echo "-DRULE=2 -DRATE=1" ;;
    basal_taylor_splice) echo "-DRULE=1 -DRATE=2" ;;
  esac
}
data_for() { [ "$1" = basal_taylor_splice ] && echo observables_splice.m || echo observables_tbill.m; }

extend_variant() {
  local tag=$1 log="../output/dsge/$1/run_extend.log"
  : > "$log"
  for b in 1 2; do $OCT "split_chain('$tag', $b)" >> "$log" 2>&1 || return 1; done
  for b in 1 2; do
    $OCT "run_model('basal','${tag}_chain$b','$(data_for "$tag")','$(macros_for "$tag") -DMODE=3 -DNBLOCKS=1 -DPOSTERIOR=0 -DMH_DRAWS=$EXTRA -DMH_DROP=$DROP')" \
      > "../output/dsge/$tag/run_extend_chain$b.log" 2>&1 &
  done
  wait
  $OCT "merge_chains('$tag')" >> "$log" 2>&1 || return 1
  $OCT "run_model('basal','$tag','$(data_for "$tag")','$(macros_for "$tag") -DMODE=4 -DMH_DROP=$DROP')" >> "$log" 2>&1
}

for tag in "${tags[@]}"; do
  ( extend_variant "$tag"; echo "exit=$?" > "../output/dsge/$tag/extend_status.txt" ) &
done
wait
failed=0
for tag in "${tags[@]}"; do
  grep -q "exit=0" "../output/dsge/$tag/extend_status.txt" || { echo "$tag: extension failed"; failed=1; }
done
exit $failed
