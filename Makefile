# Uruguay inflation dynamics: one command rebuilds everything.
#   make all        data -> DSGE (Dynare/Octave) -> SVAR -> local projections -> report
#   make download   fetch missing raw files; `make refresh` re-downloads everything (new vintage)
# Requirements: uv (Python env pinned in uv.lock), Octave 11 + Dynare 7.1 (brew install dynare),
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

.PHONY: all download refresh data dsge svar lp report test

all: report

download: $(RAW_MANIFEST)

$(RAW_MANIFEST): config/sources.yaml src/01_download.py
	$(PY) src/01_download.py

refresh:
	$(PY) src/01_download.py --refresh

# ---------------- data ----------------
$(PANELS): $(RAW_MANIFEST) src/02_build_data.py src/lib/*.py config/cpi_rules.yaml config/cpi_overrides.yaml config/series_catalog.yaml config/regimes.yaml
	$(PY) src/02_build_data.py

data/README.md: $(PANELS) src/03_data_report.py config/data_flags.yaml
	$(PY) src/03_data_report.py

data: data/README.md

# ---------------- DSGE ----------------
$(DSGE_INPUTS): $(PANELS) src/04_dsge_data.py
	$(PY) src/04_dsge_data.py

# Stage 1: mode + 2 x 100,000 MH draws for every variant; stage 2: extend the Basal chains by 150,000 draws
# with the first-stage draw covariance as proposal (only the extension is kept). See notes/dsge_deviations.md.
$(DSGE_STAMP): $(DSGE_INPUTS) dynare/basal/basal.mod dynare/gm/gm.mod dynare/run_model.m dynare/run_all.sh dynare/run_extend.sh
	dynare/run_all.sh
	dynare/run_extend.sh
	touch $@

output/dsge/%/posterior_params.csv: $(DSGE_STAMP) dynare/export_results.m
	cd dynare && $(OCTAVE) --eval "export_results('$*', '$(if $(filter gm,$*),gm,basal)')"

output/dsge/dsge_summary.json: $(DSGE_EXPORTS) src/06_dsge_export.py src/lib/dsge_post.py
	$(PY) src/06_dsge_export.py

dsge: output/dsge/dsge_summary.json

# ---------------- SVAR and local projections ----------------
output/svar/svar_meta.json: $(PANELS) src/07_svar.py src/lib/var_tools.py config/svar.yaml
	$(PY) src/07_svar.py

output/lp/lp_meta.json: output/svar/svar_meta.json src/08_local_projections.py src/lib/lp_tools.py
	$(PY) src/08_local_projections.py

svar: output/svar/svar_meta.json
lp: output/lp/lp_meta.json

# ---------------- report ----------------
report/report.md: data/README.md output/dsge/dsge_summary.json output/svar/svar_meta.json output/lp/lp_meta.json src/09_report.py src/lib/report_tables.py
	$(PY) src/09_report.py

report: report/report.md

test:
	uv run pytest -q
