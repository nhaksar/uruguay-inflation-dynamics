# Uruguay inflation dynamics

Exchange-rate pass-through, monetary transmission and the role of expectations in Uruguay since 2005.
We estimate three methods on the same data:

- a Bayesian DSGE model following Basal et al. (2016, BCU DT 002-2016), with a Galí-Monacelli (2005) benchmark;
- a small open-economy SVAR;
- Jordà (2005) local projections.

The paper is [`report/paper/paper.pdf`](report/paper/paper.pdf).
[`report/report.md`](report/report.md) is a longer technical report with every diagnostic.

**Status:** preliminary draft. The DSGE results are provisional because two of its three main variants fail a multivariate convergence test (paper, Appendix A). The SVAR and local projections include no long-run relation between prices and the exchange rate, so their pass-through estimates describe two years, not the long run (paper, Section 6).

## Use of AI

This project is an example of AI-enabled economic research.
AI tools were used to write and check the code, to search for and summarize the literature, and to draft and edit the text.
The author is responsible for the content, including any errors.

Three safeguards make the work checkable:

- estimated numbers in the paper and the report are read from the saved model output, and a missing number stops the paper's build;
- comparative claims in the report are chosen from the numbers by code, and the paper's build stops if certain claims no longer hold;
- failed diagnostics are reported, not hidden.

## Reproduce

The repo contains no data.
`make download` fetches it from the original sources, so values can differ from the committed results if a source has since been revised.

```sh
make all
```

`make all` runs every stage in order and skips stages whose inputs have not changed:
download → data panels → DSGE (Dynare) → SVAR → local projections → report.
The DSGE stage is the slow one: four models are estimated by Metropolis-Hastings in Octave with 2 chains each (400,000 draws per chain for the three Basal et al. variants, 100,000 for Galí-Monacelli), which takes roughly 10 hours on a laptop with 4 performance cores.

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
- Network access to INE, BCU, BIS, IMF, OECD, ECB, BCB, INDEC, World Bank and EIA.

## Layout

| Path | Contents |
|---|---|
| `config/` | Sources, series metadata, CPI classification rules, regime dates, SVAR spec. |
| `data/raw/` | Unmodified downloads plus `MANIFEST.csv` (URL, retrieval time, SHA-256). Not committed. |
| `data/processed/` | Monthly and quarterly analysis panels. Not committed. |
| `data/README.md` | Generated inventory: source, units, frequency, coverage and breaks per series. |
| `src/` | One script per stage (`01_download.py` … `10_paper.py`) and helpers in `src/lib/`. |
| `dynare/` | `basal/basal.mod`, `gm/gm.mod`, Octave drivers; `dynare/build/` holds Dynare's working files. |
| `notes/` | Paper extraction (`basal2016_model.md`), literature (`literature.md`), model deviations (`dsge_deviations.md`). |
| `output/` | Machine-readable results of each stage (CSV/JSON). |
| `report/` | `paper/` (LaTeX source, generated tables and figures, PDF), `report.md` and its figures. |
| `tests/` | Unit tests; run with `make test`. |

## Conventions

- Every number in `report/report.md` is read from a file in `output/` written by a script.
- Download and estimation failures stop the build. Failed MCMC diagnostics do not stop it; they are reported as failed.
- No series is interpolated. Missing values stay missing (the DSGE's Kalman filter skips them).

## License

| What | License |
|---|---|
| Code: `src/`, `dynare/`, `nix/`, `config/`, `tests/` and the build files | [MIT](LICENSE) |
| Paper, figures, results and notes: `report/`, `output/`, `notes/` and the READMEs | [CC BY 4.0](LICENSE-CC-BY-4.0) |

Third-party material keeps its own terms:

- **Data.** The series that `make download` fetches belong to their sources (listed in `config/sources.yaml`), and neither license covers them.
- **Dynare patch.** `nix/dynare-clang-openmp.patch` comes from Homebrew and changes Dynare's code, which is [GPL-3.0-or-later](https://www.gnu.org/licenses/gpl-3.0.html). MIT does not cover it.
- **Certificates.** `config/certs/` holds public certificates issued by their certificate authorities.
