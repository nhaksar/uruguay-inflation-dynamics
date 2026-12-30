# Uruguay inflation dynamics: one command rebuilds everything.
#   make all        data -> DSGE (Dynare/Octave) -> SVAR -> local projections -> report
#   make download   fetch missing raw files; `make refresh` re-downloads everything (new vintage)
# Requirements: the Nix dev shell in flake.nix (`direnv allow` or `nix develop`): uv, Octave 11 + Dynare 7.1,
#               Octave Forge packages datatypes and statistics (see README).
# Written for GNU make 3.81 (the macOS default): no grouped targets; multi-output steps use one
# representative output file or a stamp file.
PY := uv run python
OCTAVE := octave --no-gui --quiet

RAW_MANIFEST := data/raw/MANIFEST.csv
# PANELS also writes quarterly.csv and output/data/*; DSGE_INPUTS also writes observables_*.m and the
# other .inc files; DSGE_STAMP is touched after all MCMC runs finish.
PANELS := data/processed/monthly.csv
DSGE_INPUTS := dynare/common/calibration_data.inc
DSGE_STAMP := output/dsge/.estimated
DSGE_TAGS := basal_taylor basal_mccallum basal_taylor_splice gm
DSGE_EXPORTS := $(foreach t,$(DSGE_TAGS),output/dsge/$(t)/posterior_params.csv)

.PHONY: all download refresh data dsge svar lp report paper test

all: report

download: $(RAW_MANIFEST)

# The script skips files it already has and then leaves the manifest untouched, so touch it to mark the
# check as done (only the timestamp changes; downloads stay byte-for-byte).
$(RAW_MANIFEST): config/sources.yaml src/01_download.py
	$(PY) src/01_download.py
	touch $@

refresh:
	$(PY) src/01_download.py --refresh

# ---------------- data ----------------
# Only the modules the data build imports, so that editing report or model code does not rebuild the data
# (and with it every DSGE estimation downstream).
DATA_LIBS := src/lib/common.py src/lib/cpi_*.py src/lib/derived.py src/lib/parsers_*.py

$(PANELS): $(RAW_MANIFEST) src/02_build_data.py $(DATA_LIBS) config/cpi_rules.yaml config/cpi_overrides.yaml config/series_catalog.yaml config/regimes.yaml
	$(PY) src/02_build_data.py

data/README.md: $(PANELS) src/03_data_report.py config/data_flags.yaml
	$(PY) src/03_data_report.py

data: data/README.md

# ---------------- DSGE ----------------
$(DSGE_INPUTS): $(PANELS) src/04_dsge_data.py
	$(PY) src/04_dsge_data.py

# Stage 1: mode + 2 x 100,000 MH draws for every variant. Stages 2 and 3: extend each Basal chain by
# 150,000 draws twice, each time with the previous stage's draw covariance as the proposal; stages 2 and 3
# are kept. Roughly 10 hours on a 4-performance-core laptop. See notes/dsge_deviations.md item 28.
$(DSGE_STAMP): $(DSGE_INPUTS) dynare/basal/basal.mod dynare/gm/gm.mod dynare/run_model.m dynare/run_all.sh \
               dynare/run_extend.sh dynare/split_chain.m dynare/merge_chains.m
	dynare/run_all.sh
	dynare/run_extend.sh
	touch $@

output/dsge/%/posterior_params.csv: $(DSGE_STAMP) dynare/export_results.m
	cd dynare && $(OCTAVE) --eval "export_results('$*', '$(if $(filter gm,$*),gm,basal)')"

output/dsge/dsge_summary.json: $(DSGE_EXPORTS) src/06_dsge_export.py src/lib/dsge_post.py
	$(PY) src/06_dsge_export.py

# Re-solves of each Basal variant at its posterior mean with psi1, alphaPiS or thetaF moved (seconds; no estimation).
# basal.mod is a prerequisite because the driver copies its model section; editing it also re-runs the MCMC above.
CF_DEPS := $(DSGE_STAMP) dynare/basal/basal.mod dynare/premium_counterfactuals.m dynare/basal/premium_counterfactuals.inc
PREMIUM_CF := $(foreach t,basal_taylor basal_mccallum basal_taylor_splice,output/dsge/$(t)/premium_counterfactuals.csv)

output/dsge/basal_taylor/premium_counterfactuals.csv: $(CF_DEPS)
	cd dynare && $(OCTAVE) --eval "premium_counterfactuals('basal_taylor', 'observables_tbill.m', '-DRULE=1 -DRATE=1')"
output/dsge/basal_mccallum/premium_counterfactuals.csv: $(CF_DEPS)
	cd dynare && $(OCTAVE) --eval "premium_counterfactuals('basal_mccallum', 'observables_tbill.m', '-DRULE=2 -DRATE=1')"
output/dsge/basal_taylor_splice/premium_counterfactuals.csv: $(CF_DEPS)
	cd dynare && $(OCTAVE) --eval "premium_counterfactuals('basal_taylor_splice', 'observables_splice.m', '-DRULE=1 -DRATE=2')"

# Mode re-searches with the measurement-error variances halved, kept and doubled (tens of minutes; no MCMC).
ME_SENSITIVITY := output/dsge/basal_taylor/me_sensitivity.csv
$(ME_SENSITIVITY): $(DSGE_STAMP) dynare/basal/basal.mod dynare/me_sensitivity.m dynare/basal/me_sensitivity.inc
	cd dynare && $(OCTAVE) --eval "me_sensitivity('basal_taylor', 'observables_tbill.m', '-DRULE=1 -DRATE=1', [0.5 1 2])"

dsge: output/dsge/dsge_summary.json $(PREMIUM_CF) $(ME_SENSITIVITY)

# ---------------- SVAR and local projections ----------------
output/svar/svar_meta.json: $(PANELS) src/07_svar.py src/lib/var_tools.py config/svar.yaml
	$(PY) src/07_svar.py

output/lp/lp_meta.json: output/svar/svar_meta.json src/08_local_projections.py src/lib/lp_tools.py
	$(PY) src/08_local_projections.py

# Roots of the log-level SVARs and the same model in first differences (about 20 seconds).
output/svar/stability.csv: output/svar/svar_meta.json src/07b_var_diagnostics.py
	$(PY) src/07b_var_diagnostics.py

svar: output/svar/svar_meta.json output/svar/stability.csv
lp: output/lp/lp_meta.json

# ---------------- report ----------------
report/report.md: data/README.md output/dsge/dsge_summary.json $(PREMIUM_CF) $(ME_SENSITIVITY) output/svar/svar_meta.json output/svar/stability.csv output/lp/lp_meta.json config/target_ranges.yaml src/09_report.py src/lib/report_*.py
	$(PY) src/09_report.py

report: report/report.md

# ---------------- paper ----------------
# Not part of `make all`: needs a TeX distribution with latexmk (see README).
report/paper/generated/values.tex: report/report.md src/10_paper.py
	$(PY) src/10_paper.py

report/paper/paper.pdf: report/paper/paper.tex report/paper/generated/values.tex
	cd report/paper && latexmk -pdf -interaction=nonstopmode -halt-on-error paper.tex

paper: report/paper/paper.pdf

test:
	uv run pytest -q
