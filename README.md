# Uruguay inflation dynamics

Exchange-rate pass-through, monetary transmission and the role of expectations in Uruguay since 2005.
We estimate the three methods on the same data:

- a Bayesian DSGE model following Basal et al. (2016, BCU DT 002-2016), with a Galí-Monacelli (2005) benchmark;
- a small open-economy SVAR;
- Jordà (2005) local projections.

Results are in `report/report.md`.

## Reproduce

The repo contains no data.
`make download` fetches it from the original sources, so values can differ from the committed results if a source has since been revised.

```sh
make all
```

`make all` runs every stage in order and skips stages whose inputs have not changed:
download → data panels → DSGE (Dynare) → SVAR → local projections → report.
The DSGE stage is the slow one: four Metropolis-Hastings runs (2 chains × 100,000 draws each) run in parallel in Octave and take a few hours.

| Target | What it does |
|---|---|
| `make download` | Fetches raw files listed in `config/sources.yaml` into `data/raw/` (skips files already present). |
| `make refresh` | Re-downloads everything, i.e. a new data vintage. |
| `make data` | Builds `data/processed/*.csv` and renders `data/README.md`. |
| `make dsge` | Builds DSGE observables, estimates all variants, exports posterior results. |
| `make svar`, `make lp` | SVAR and local projections. |
| `make report` | Renders `report/report.md` from the stage outputs. |
| `make paper` | Builds `report/paper/paper.pdf`, the LaTeX version for circulation. Needs `latexmk` and TeX Live with `newtx` and `threeparttable`. |

## Requirements

Run `make nix` to set up Nix and direnv step by step.
It explains each tool, asks before every change, and skips what you already have.
It works on Apple Silicon Macs and 64-bit Linux, including WSL2; Intel Macs are not supported.

- [Nix](https://nixos.org/) with flakes enabled, plus [direnv](https://direnv.net/) (optional).
  `direnv allow` (or `nix develop`) enters a shell with everything below; `flake.lock` pins the versions.
  - Octave 11.3 with the Octave Forge packages `statistics` and `datatypes`, which Dynare needs under Octave.
  - Dynare 7.1, built from source by `nix/dynare.nix` (the first build takes a few minutes; nixpkgs has no Dynare).
    The shell sets `DYNARE_ROOT`, which `dynare/add_dynare_path.m` puts on the Octave path.
  - [uv](https://docs.astral.sh/uv/) on Nix's Python 3.13; Python packages are pinned in `pyproject.toml` and `uv.lock`.
- Network access to INE, BCU, BIS, IMF, OECD, ECB, BCB, INDEC, World Bank and EIA. FRED is not used (it was unreachable from the build machine).

## Layout

| Path | Contents |
|---|---|
| `config/` | Sources, series metadata, CPI classification rules, regime dates, SVAR spec. |
| `data/raw/` | Unmodified downloads plus `MANIFEST.csv` (URL, retrieval time, SHA-256). Not committed. |
| `data/processed/` | Monthly and quarterly analysis panels. Not committed. |
| `data/README.md` | Generated inventory: source, units, frequency, coverage and breaks per series. |
| `src/` | One script per stage (`01_download.py` … `09_report.py`) and helpers in `src/lib/`. |
| `dynare/` | `basal/basal.mod`, `gm/gm.mod`, Octave drivers; `dynare/build/` holds Dynare's working files. |
| `notes/` | Paper extraction (`basal2016_model.md`), literature (`literature.md`), model deviations (`dsge_deviations.md`). |
| `output/` | Machine-readable results of each stage (CSV/JSON). |
| `report/` | `report.md` and figures. |

## Conventions

- Every number in `report/report.md` is read from a file in `output/` written by a script.
- Download and estimation failures stop the build. Failed MCMC diagnostics do not stop it; they are reported as failed.
- No series is interpolated. Missing values stay missing (the DSGE's Kalman filter skips them).
