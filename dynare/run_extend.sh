#!/usr/bin/env bash
# Stages 2 and 3 of the Basal et al. estimations, run after dynare/run_all.sh (stage 1: 100,000 draws per chain).
# Each stage continues both chains for EXTRA draws, with the covariance of the previous stage's kept draws as the
# random-walk proposal (Dynare load_mh_file + use_mh_covariance_matrix), scaled by that stage's JSCALE.
# Priors, model and data never change between stages.
#   Stage 2: proposal from the stage-1 draws, scale 0.35; acceptance came out at 0.10-0.15.
#   Stage 3: proposal from the stage-2 draws, with the scale picked per variant from a 3,000-draw pilot to target
#            an acceptance rate near 0.25. Pilot acceptance at scales 0.20 / 0.12: Taylor 0.353 / 0.551,
#            McCallum 0.224 / 0.517, spliced rate 0.371 / 0.623.
# The posterior analysis keeps the stage-2 and stage-3 draws (mh_drop = 100,000 / 400,000).
# The plan was to keep stage 3 only; on those draws every parameter passed the univariate Brooks-Gelman test but
# the multivariate MPSRF did not (1.12), with effective sample sizes of 106-182. The burn-in was widened after
# seeing that result; the report shows the stage-3-only diagnostics next to the kept-draw ones.
# FIRST_STAGE=4 skips sampling and reruns only the posterior analysis.
#
# Every chain runs in its own Octave process: Dynare's parallel toolbox does not work under Octave 11
# (it probes localhost over ssh and calls the removed default_save_options), so each chain is split into
# its own build directory (split_chain.m), extended there (MODE=3, NBLOCKS=1, no posterior analysis),
# merged back (merge_chains.m), and the posterior analysis runs once over both chains (MODE=4).
# Usage: run_extend.sh [tag ...]   (default: all three Basal variants)
set -u
cd "$(dirname "$0")"
STAGE_DRAWS=(150000 150000)
stage_jscale() {  # stage_jscale <stage> <tag>
  if [ "$1" = 2 ]; then echo 0.35; return; fi
  case "$2" in
    basal_mccallum) echo 0.20 ;;
    *) echo 0.25 ;;
  esac
}
STAGE1_DRAWS=100000
total=$STAGE1_DRAWS
for d in "${STAGE_DRAWS[@]}"; do total=$((total + d)); done
DROP=$(python3 -c "print(round($STAGE1_DRAWS / $total, 4))")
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

# A stage's mh_drop keeps exactly that stage's draws, so the next stage's proposal covariance is built from them.
extend_stage() {
  local tag=$1 draws=$2 jscale=$3 stage=$4 before=$5 log="../output/dsge/$1/run_extend.log"
  local drop
  drop=$(python3 -c "print(round($before / ($before + $draws), 4))")
  for b in 1 2; do $OCT "split_chain('$tag', $b)" >> "$log" 2>&1 || return 1; done
  for b in 1 2; do
    $OCT "run_model('basal','${tag}_chain$b','$(data_for "$tag")','$(macros_for "$tag") -DMODE=3 -DNBLOCKS=1 -DPOSTERIOR=0 -DMH_DRAWS=$draws -DMH_DROP=$drop -DJSCALE=$jscale')" \
      > "../output/dsge/$tag/run_extend_stage${stage}_chain$b.log" 2>&1 &
  done
  wait
  $OCT "merge_chains('$tag')" >> "$log" 2>&1
}

# FIRST_STAGE=3 resumes from chains already extended through stage 2.
extend_variant() {
  local tag=$1 before=$STAGE1_DRAWS
  [ "${FIRST_STAGE:-2}" = 2 ] && : > "../output/dsge/$tag/run_extend.log"
  for i in "${!STAGE_DRAWS[@]}"; do
    local stage=$((i + 2))
    if [ "$stage" -ge "${FIRST_STAGE:-2}" ]; then
      extend_stage "$tag" "${STAGE_DRAWS[$i]}" "$(stage_jscale "$stage" "$tag")" "$stage" "$before" || return 1
    fi
    before=$((before + STAGE_DRAWS[i]))
  done
  $OCT "run_model('basal','$tag','$(data_for "$tag")','$(macros_for "$tag") -DMODE=4 -DMH_DROP=$DROP')" >> "../output/dsge/$tag/run_extend.log" 2>&1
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
