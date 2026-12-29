# DSGE: deviations from Basal et al. (2016)

Model file: `dynare/basal/basal.mod`. Extraction of the paper: `notes/basal2016_model.md`. Each item says what changed, why, and what it affects.

## Sample and data

1. **Sample: 2005Q2–2026Q2 (85 quarters), not 2005Q2–2014Q4 (39).** The goal asks for 2005 onward. The longer sample spans the 2013–2020 aggregates regime and the September 2020 return to a rate instrument, so neither policy rule fits every sub-period. Both rule variants are estimated on the full sample, as the paper did on its own sample.
2. **Policy-rate observable: IMF MFS Treasury-bill yield (`GSTBILY`), not the 30-day LRM rate.** No downloadable LRM yield history exists, and the IMF does not document which instrument it uses. The regime splice (call rate in rate regimes, T-bill yield in aggregates regimes) is the robustness variant (`RATE=2`). It is not the baseline because it has 2.2–4.0 pp level jumps at the regime dates (user decision at the Step 1 checkpoint).
3. **R\* is the Fed policy rate (BIS, target midpoint), not 3-month LIBOR.** LIBOR was discontinued in 2023, and FRED is unreachable from this pipeline.
4. **Observables dropped:**
   - EMBI/UBI spread `xi`: no public download.
   - Sectoral value added `gam_YCo`, `gam_YCL`: BCU publishes 1-digit aggregates only.
   - The two export-volume observables `gam_xCL*`, `gam_xH*`: replaced by one observable, total real exports `dx_obs` (national accounts), matched to x^H\* + x^CL\* + y^Co.
   - The paper uses 24 observables (`rer_obs` appears only in its measurement-error table); we use 20.
5. **Foreign "relevant" GDP and prices are rebuilt.** Partners: Brazil, Argentina, US, China, EU/euro area. Weights are previous-year export shares, as the paper describes. China enters partner GDP only from 2011Q1, because OECD q/q growth starts then.
6. **Export commodity prices p^Co\* and p^CL\* are rebuilt** from BCU export price indices:
   - Co: soy, rice, paper/pulp.
   - CL: meat, dairy.
   - Weights are 2005–2024 average export values.
   - Pulp gets a small weight because free-zone exports are missing from customs data.
7. **CPI components H, F, CL and FVA are rebuilt from INE item indices.** See `output/data/cpi_validation.md`. CPI-basket weights come from the rebuilt base-2010 basket: oCX 0.7156, oCD 0.5816, oCL 0.2205 (paper: 0.7171, 0.6425, 0.2031).
8. **Seasonal adjustment uses STL instead of X-12-ARIMA**, because no X-13 binary exists for macOS/arm64. Official BCU seasonally adjusted GDP is used. As in the paper, wages and financial variables are not adjusted.
9. **Measurement errors are calibrated at 10% of each domestic observable's sample variance**, not the paper's Annex C.5 values, which were set for a different sample. Foreign exogenous observables have no measurement error.

## Model equations (Annex A typos and ambiguities resolved)

10. **CL demand uses o_CL:** x^CL = o_CL (p^CL/p^CD)^(-η_CL) x^CD, following Section 2.3.8. Annex A prints (1 − o_CL).
11. **Imported-goods marginal cost is p^F mc^F = rer · p^F\*** (the law of one price in Section 2.5). Annex A prints rer / p^F\*. The same applies to CL.
12. **The trade balance values commodity exports in pesos:** rer · p^Co\* · y^Co. Annex A omits rer.
13. **Country premium:** ξ = ξ̄ exp[−ψ1(·) − ψ2(·) + log ζ1 + log ζ2]. The minus signs follow Section 2.5; Annex A prints a plus on ψ1.
14. **Taylor rule follows Section 2.4.1 and Table 2.** It responds to output growth, y_t/y_{t−1}, and has no real-exchange-rate term. Annex A prints the output level and an α_rer term that the paper never estimates.
15. **Exported H\* demand uses the export price:** x^H\* = o\* (p^H\*/rer)^(−η\*) y\*. Annex A prints p^H, which would make the separate H\* Calvo block irrelevant for export demand.
16. **The wage-setting recursion uses FW_{t+1}.** Annex A prints FW_t on the right-hand side.
17. **Wage indexation includes steady-state trend growth ā.** Annex A writes w_{t−1}/w_t without trend growth. With ā ≠ 1 that would leave steady-state wage dispersion.
18. **Profit remittances abroad include both CL and Co** (Section 2.5). Annex A includes only Co.

## Shock specification

19. **Mark-up (cost-push) shocks multiply real marginal cost** in the H, F and CL price-setting conditions. The paper instead scales the demand elasticity ε·eos_t. To first order the two are equivalent up to a rescaling of the shock, so **estimated mark-up shock standard deviations are not comparable with the paper's Table 3.** The exported-H\* mark-up shock is omitted because the paper estimates no parameters for it.
20. **FVA is an exogenous AR(1) relative price p^FVA**, not exogenous FVA inflation. With exogenous inflation the FVA relative price has a unit root. AR parameters come from data (ρ 0.947), analogous to Annex C.3.
21. **The inflation target π^T is constant at the sample mean.** The paper lists π^T among the exogenous processes but reports no parameters for it.
22. **One risk-premium shock instead of two.** The paper's country-risk (ζ1) and exchange-rate (ζ2) shocks both enter the premium ξ additively. Without the spread observable they are observationally equivalent: a first mode search returned identical persistence and standard deviations for both. They are merged into a single shock e_zeta, which is the "risk premium" shock in the IRFs.

## Calibration

23. **β = 0.9975.** The paper does not report β. Sample means imply β = āπ̄/R̄ = 1.0026 > 1, i.e. a real rate below trend growth (the paper's own calibration has the same issue: R = π = 1.02, a = 1.01). Observables are demeaned, so this only affects dynamics through β itself.
24. **ψ2 = 0**, because the paper reports no value.
25. **Export shares come from data:** Co exports/GDP = 0.0278 and CL exports/GDP = 0.0464, both 2016–2025 means of goods exports over nominal GDP in USD. The paper's s_Co = 0.03 and s_CL = 0.07 are value-added shares. With s_CL = 0.07 as gross CL supply, CL exports were only 0.4% of model GDP.
26. **φ_m (interest elasticity of money demand, Taylor variant) is fixed at the paper's estimate of 0.30.** Annex D gives no prior for it.
27. **Steady-state net foreign assets are large and positive.** With tb = 0, net foreign assets must finance profit remittances, so rer·b\* = remittances/(1/β − 1) ≈ 11 quarters of model GDP. Only deviations from this level enter the premium.
    Because the premium responds to the *percentage* deviation of rer·b\* (item 13), and the stock is large, that deviation is close to the percentage change in rer itself: a depreciation raises the peso value of the assets and lowers the premium at once. Uruguay is a net debtor, so in the data the valuation effect has the opposite sign. See item 30.

## Estimation

28. **Mode by csminwel, then three-stage random-walk Metropolis–Hastings with 2 chains.**
    The paper ran MH only for IRF bands and reports no convergence diagnostics.
    - Stage 1 (`dynare/run_all.sh`): 100,000 draws per chain, proposal scaled from the inverse Hessian at the mode.
      For the Taylor baseline this stage did not converge (two-chain max PSRF 1.17, MPSRF 1.75 on the second half of each chain), because the 40-parameter posterior mixes slowly.
    - Stage 2 (`dynare/run_extend.sh`): each chain continues for 150,000 draws, using the covariance of the stage-1 draws as the proposal (Dynare `load_mh_file` with `use_mh_covariance_matrix`) at scale 0.35.
      On the stage-2 draws every parameter passed the univariate test (max PSRF 1.018 Taylor, 1.057 McCallum, 1.019 spliced rate) but the multivariate MPSRF did not (1.125, 1.265, 1.118).
      Acceptance was 0.10–0.15, so the proposal was too wide.
    - Stage 3 (`dynare/run_extend.sh`): each chain continues for another 150,000 draws, with the covariance of the stage-2 draws as the proposal.
      The scale was chosen per variant from a 3,000-draw pilot to target acceptance near 0.25 (0.25 for the Taylor variants, 0.20 for McCallum).
      The plan was to keep only the stage-3 draws (`mh_drop` = 0.625 of 400,000).
      On those, every parameter again passed the univariate test (max PSRF 1.019 Taylor, 1.016 spliced rate) but MPSRF did not (1.121, 1.115), with minimum effective sample sizes of 106–182 stored draws.
      The chains' mean log posteriors agreed (4326.5 vs 4326.1 for Taylor, within-chain s.d. 4.8), and MPSRF rose when the sample was halved, which points to Monte Carlo noise rather than chains in different regions.
    - **The burn-in was then widened to keep stages 2 and 3 (`mh_drop` = 0.25), after seeing the stage-3 result** (user decision).
      The report shows the stage-3-only diagnostics next to the kept-draw ones.
    - Priors, model and data are unchanged between stages; only the proposal changes, which leaves the target posterior unchanged.
      Brooks–Gelman PSRF and MPSRF on the kept draws are computed in `src/06_dsge_export.py` and reported as pass or fail at 1.1.
    - The Taylor baseline's stage 2 was run with Dynare's `mh_recover` after an interruption rather than through `split_chain.m`/`merge_chains.m`.
      Both routes continue each chain from its last stored draw with the same proposal, so the draws are statistically equivalent.

## Priors

30. **ψ1 (debt elasticity of the premium): the prior is now the paper's inverse gamma with mean 0.005 (Annex D).**
    The first estimation used mean 0.5, a departure that was never logged and for which we found no reason.
    Its posterior means were 0.32 (Taylor), 0.19 (McCallum) and 0.23 (spliced rate); together with item 27 they made the premium fall as soon as the peso depreciated, so the risk-premium shock depreciated the peso for one quarter and the CPI fell.
    `dynare/premium_counterfactuals.m` re-solved each variant at that posterior mean with ψ1 = 0.01 and restored a depreciation lasting about a year; α_πS = 0 or θF = 0.73 did not.
    All three Basal variants were then re-estimated with the paper's prior (burn-in and stage-3 proposal scales fixed beforehand).
    Posterior means are now 0.030 (Taylor), 0.015 (McCallum) and 0.017 (spliced rate), against the paper's mode of 0.01.
    In the Taylor and spliced-rate variants the CPI now rises after a risk-premium shock, but most of the depreciation still unwinds within a year; in the McCallum variant the peso is stronger than before the shock from the third quarter and the CPI falls, and ψ1 = 0.01 does not change that (report section 4; `output/dsge/<variant>/premium_counterfactuals.csv`).

## Galí–Monacelli benchmark (`dynare/gm/gm.mod`)

29. **Canonical log-linear Galí–Monacelli model (Galí 2008, ch. 7)**, extended in four ways to take it to data:
    - interest-rate smoothing, plus responses to output growth and depreciation, in a CPI-inflation rule;
    - an AR(1) demand shock in the IS curve;
    - an AR(1) cost-push shock in the domestic Phillips curve;
    - an AR(1) wedge in the risk-sharing / terms-of-trade condition, which plays the role of the risk-premium shock.

    Openness α = 0.2994, the imported-goods (F) share of the CPI. Observables: GDP growth, CPI and H inflation, the policy rate, depreciation, partner GDP growth and partner USD inflation. These are the same series, with the same demeaning, as in the Basal model.
