# Basal et al. (2016): model extraction

Basal, J., Carballo, P., Cuitiño, F., Frache, S., Mourelle, J., Rodríguez, H., Rodríguez, V. and Vicente, L. (2016). "Un modelo estocástico de equilibrio general para la economía uruguaya." Banco Central del Uruguay, Documento de Trabajo 002-2016. 72 pp.

- PDF: https://www.bcu.gub.uy/Estadisticas-e-Indicadores/Documentos%20de%20Trabajo/2.2016.pdf
- RePEc: `RePEc:bku:doctra:2016002`
- Page numbers below are the paper's own (they match the PDF page index).

## Does the paper match the brief?

Yes on identity: same title, same eight authors, same series number. The substance also matches: a Bayesian, estimated New Keynesian DSGE model for a small open economy, solved and estimated in Dynare.

Points where the paper is narrower than, or different from, what the goal assumes:

1. **Two policy-rule variants.** The paper estimates the model twice on the same sample: once with a Taylor rule on the interest rate, once with a McCallum-type money-growth rule (M1'). Each variant gets its own money-demand block. The goal names one DSGE, so I have to pick one variant or run both.
2. **Sample and frequency.** Quarterly data, 2005Q2–2014Q4, 39 observations. The goal's sample (2005 onward) runs through the 2013–2020 aggregates regime and the TPM regime that began in September 2020.
3. **Policy rate observable.** The paper uses the 30-day peso LRM rate (Letras de Regulación Monetaria), not the call rate or TPM.
4. **Observables built by BCU staff.** Several of the 24 observables come from internal BCU aggregations: the H/F/CL/FVA CPI splits, "relevant" foreign GDP, "relevant" international prices, and commodity export price indices. These may not be downloadable.
5. **No expectations block.** Inflation expectations are not an observable and have no equation. The "role of expectations" part of the goal has to come from the SVAR, the LPs, or an extension.
6. **"Commodity" and "cost-push" shocks.** Commodity shocks enter as AR(1) endowment and price shocks for two sectors: Co (pulp, rice, soy, wheat) and CL (meat and dairy). Cost-push shocks are the mark-up shocks `eos_H`, `eos_F` and `eos_CL`. The goal's five IRF shocks all map onto shocks in the model:

| Goal shock | Paper shock |
|---|---|
| monetary | `eps_eR` (Taylor), `eps_eR`/ΔM1' (McCallum) |
| risk premium | `eps_zeta` (country risk), `eps_zeta2` (exchange rate) |
| foreign demand | `eps_y*` |
| commodity | `eps_pCo*`, `eps_pCL*` (prices), `eps_yCo`, `eps_yCL` (output) |
| cost-push | `eps_eos_H`, `eps_eos_F`, `eps_eos_CL` |

## Structure (Section 2)

- **Households:** external habits (ς), log utility, Frisch elasticity 1/φ, preference shock `v`, labour-supply shock `ls`. They hold domestic bonds, foreign bonds (with an endogenous country premium ξ) and loans to entrepreneurs. Wages are set Calvo-style (θ_W) with indexation ϑ_W to past CPI inflation and to the inflation target π^T.
- **Capital producers/entrepreneurs:** investment-adjustment cost γ, investment shock `u`, depreciation δ.
- **Domestic goods (H):** Cobb-Douglas in K and h with transitory TFP `z` and a unit-root labour-augmenting trend `A` (growth `a`). Calvo pricing θ_H with indexation ϑ_H and mark-up shock `eos_H`. Exported H goods (H*) have their own Calvo parameters θ_H*, ϑ_H*.
- **Meat and dairy (CL):** endowment `y^CL` (AR(1) relative to trend). Domestic price is Calvo θ_CL/ϑ_CL, with marginal cost equal to the international price in pesos (`p^CL mc^CL = rer/p^CL*`), plus mark-up shock `eos_CL`. A share χ_CL is domestically owned.
- **Export commodities (Co):** endowment `y^Co`, all exported, priced at rer·p^Co*. A share χ_Co is domestically owned.
- **Fruit, vegetables and administered prices (FVA):** exogenous relative-price inflation `π^FVA`.
- **Imports (F):** imported at rer·p^F*. Local currency pricing via Calvo θ_F/ϑ_F (this produces the incomplete short-run pass-through), with mark-up shock `eos_F`.
- **Final consumption:** nested CES. (H, CL) → CD with η_CL and share o_CL; (CD, F) → X ("exclusión"/core, 72% of CPI) with η_CD and o_CD; (X, FVA) → C with η_CX and o_CX. Investment is CES over (H, F) with η_I and o_I.
- **Government:** exogenous G (AR(1)), lump-sum taxes, receives the domestically owned share of commodity rents.
- **Rest of world:** H* export demand `x^H* = o*(p^H/rer)^(-η*) y*`. Exogenous AR(1) processes for y*, π*, R*, p^F*, p^Co*, p^CL*.
- **Country premium (Adolfson et al. 2008):** ξ_t = ξ̄ exp[−ψ1 (rer·b*/A − rer·b̄*)/(rer·b̄*) − ψ2 (E π^S_{t+1} π^S_t − π^S²)/π^S² + (ζ1_t − ζ1)/ζ1 + (ζ2_t − ζ2)/ζ2]. ζ1 is the country-risk shock and ζ2 the exchange-rate (UIP) shock.

## Equilibrium conditions (Annex A, pp. 52–57, stationarised by A_{t−1})

Households
- λ_t = (c_t − ς c_{t−1}/a_{t−1})^{−σ} − βς E_t{(v_{t+1}/v_t)(c_{t+1}a_t − ς c_t)^{−σ}}
- w_t mc^W_t = ls_t κ h_t^φ / λ_t
- λ_t = (β/a_t) R_t E_t{(v_{t+1}/v_t) λ_{t+1}/π_{t+1}}
- λ_t = (β/a_t) R*_t ξ_t E_t{(v_{t+1}/v_t) π^S_{t+1} λ_{t+1}/π_{t+1}}

Final consumption goods
- CES aggregators for c, c^X, x^CD (above), and the demands:
  - c^FVA = (1−o_CX)(p^FVA)^{−η_CX} c
  - c^X = o_CX (p^X)^{−η_CX} c
  - x^CD = o_CD (p^CD/p^X)^{−η_CD} c^X
  - x^CF = (1−o_CD)(p^F/p^X)^{−η_CD} c^X
  - x^CL = (1−o_CL)(p^CL/p^CD)^{−η_CL} x^CD
  - x^CH = (1−o_CL)(p^H/p^CD)^{−η_CL} x^CD

  The paper prints x^CL with (1−o_CL) on p. 52. On p. 24, Section 2 has C^CL = o_CL(·) and C^CH = (1−o_CL)(·). I follow Section 2.
- p^FVA_t / p^FVA_{t−1} = π^FVA_t / π_t

Investment goods
- CES over (x^IH, x^IF) with η_I and o_I
- k_t = (1−δ) k_{t−1}/a_{t−1} + [1 − (γ/2)((i_t/i_{t−1}) a_{t−1} − ā)²] u_t i_t
- λ_t = (β/a_t) E_t{(v_{t+1}/v_t) λ_{t+1} R^L_{t+1}/π_{t+1}}
- k_{t−1}/h^d_t = a_{t−1} (α/(1−α)) w_t / r^K_t
- Tobin's q condition (p. 53) and R^L_t/π_t = (r^K_t + q_t(1−δ))/q_{t−1}

Domestic goods H
- mc^H_t = (r^K)^α w^{1−α} / (α^α (1−α)^{1−α} z_t a_t^{1−α})
- f^H recursions (two auxiliary sums, numerator and denominator), price index, π^H law of motion, price dispersion Δ^H
- x^H* Δ^H* + (y^H − x^H*) Δ^H = z_t (k_{t−1}/a_{t−1})^α (a_t h^d_t)^{1−α}
- The same block for exported H* with θ_H*, ϑ_H*, ε_H*

Meat and dairy CL
- p^CL mc^CL = rer/p^CL*, plus Calvo recursions with eos_CL, and Δ^CL

Imports F
- p^F mc^F = rer/p^F*, plus Calvo recursions with eos_F, and m_t = y^F_t Δ^F_t

Wages
- f^W recursions, wage index, Δ^W, h_t = h^d_t Δ^W_t

Monetary policy
- **Taylor rule (as printed in Annex A):** R_t/R = (R_{t−1}/R)^{ρ_R} [(π_t/π^T_t)^{α_π} (y_t/y)^{α_y} (π^S_t/π^S)^{α_πS} (rer_t/rer)^{α_rer}]^{1−ρ_R} exp(ε^R_t). Section 2.4.1 (p. 25) instead uses output growth, (Y_t/Y_{t−1})/(A_{t−1}/A_{t−2}), and drops rer. Table 2 estimates α_y as the "respuesta al crecimiento" and reports no α_rer. **I follow p. 25 and Table 2: output growth, no rer term.**
- **McCallum rule:** ΔM̂_t = −α_π(π̂_t − π̂^T_t) − α_y ΔŶ_t − α_vel (1/4)(vel̂_t − vel̂_{t−4}) − α_πS π̂^S_t − α_rer rêr_t + ε^R_t. Table 2 estimates MR_PI, MR_Y, MR_PIS and MR_vel, but no rer response.
- **Money demand:** in the Taylor variant, m^d = y R^{−φ_m} ν. In the McCallum variant, an error-correction form (Brum, Bucacos and Carballo 2010) with φ_co0, φ_coR, φ_coS, φ_ecR (printed φ_R), φ_ecY and φ_ecπ.

Aggregation and the external sector
- y^H = x^CH + x^IH + g + x^H*
- rer_t / rer_{t−1} = π^S_t π*_t / π_t
- y_t = c_t + i_t + g_t + x^H*_t + x^CL*_t + y^Co_t − m_t (real GDP)
- tb_t = p^H* x^H* + rer p^CL* x^CL* + p^Co* y^Co − rer p^F* m
- rer b*_t = rer (b*_{t−1}/(a_{t−1}π*_t)) R*_{t−1} ξ_{t−1} + tb_t − (1−χ) rer p^Co* y^Co
- p^Y y = c + p^I i + p^H g + tb
- y^F = x^CF + x^IF; y^CL = (x^CL + x^CL*) Δ^CL
- Exogenous AR(1) in logs: v, u, z, a, ζ, π^T, π^FVA, R*, π*, p^CL*, p^F*, p^Co*, y^Co, y^CL, y*, g, e^R, ν, eos_CL, eos_H, eos_H*, eos_F (plus auxiliary lags auxi, auxi2, auxi3 for the vel_{t−4} term)

Model size: 77 endogenous variables, 24 exogenous variables, 24 observables (p. 32).

## Observables (Annex B.1, p. 58)

| Name | Series | Transform |
|---|---|---|
| gam_Md | M1', quarterly average | Δlog |
| R | 30-day peso LRM rate, quarterly average | log(1+R/100), quarterly rate |
| pi | CPI, quarterly average | Δlog |
| piH | CPI non-tradables excluding FVA ("NTX") | Δlog |
| piF | CPI tradables excluding FVA, meat and dairy | Δlog |
| piCL | CPI meat and dairy (excluding administered dairy) | Δlog |
| piFVA | CPI fruit, vegetables and administered prices | Δlog |
| gam_Wnom | private nominal wage index (after tax) | Δlog |
| gam_Y | real GDP | Δlog |
| gam_YCo | real GVA of pulp, rice, cereals | Δlog |
| gam_YCL | real GVA of livestock, meat, dairy | Δlog |
| gam_G | real general-government consumption | Δlog |
| gam_C | real private consumption | Δlog |
| gam_I | real GFCF | Δlog |
| gam_Y_* | trade-weighted partner GDP (AR, BR, US, MX, DE, ES, UK, IT, CN) | Δlog |
| R* | 3-month USD LIBOR | log(1+L/100), quarterly rate |
| pF* | import deflator in USD / partner prices | log level |
| xi | EMBI Uruguay | log(1+EMBI/10000), quarterly rate |
| pi* | trade-weighted partner prices in USD | Δlog |
| piS | interbank UYU/USD, quarterly average | Δlog |
| pCL* | meat and dairy export price index (USD) / P* | log level |
| pCo* | pulp, soy, rice export price index (USD) / P* | log level |
| gam_xCL*_obs | real meat and dairy exports | Δlog |
| gam_xH*_obs | real exports excluding CL and Co | Δlog |

Measurement errors (Annex C.5, s.d.×100) on piCL 0.70, piF 0.43, piFVA 0.28, piH 0.11, pi 0.19, gam_Wnom 0.76, rer 4.42, R 0.28, piS 1.78, gam_G 0.27, gam_C 0.48, gam_I 1.95, gam_Y 0.42, gam_Md 0.59 and gam_xCL* 3.09. The list includes `rer_obs`, which Annex B.1 omits, so the paper is inconsistent about whether rer is observed.

Data treatment (p. 33): most series seasonally adjusted with X-12-ARIMA (not financial variables or wages), then made stationary and demeaned.

## Calibration (Annex C)

- Deep parameters: σ=1, φ=1, α=0.3, δ=0.015, ε_H=ε_H*=ε_CL=ε_F=ε_W=11.
- CPI basket weights (2010): o_CX=0.7171, o_CD=0.6425, o_CL=0.2031; o_I=0.41.
- Domestically owned shares: χ_CL=0.70, χ_Co=0.37.
- Steady state: tb/y=0, g share 0.13, Co share 0.03, CL share 0.07, π=1.02 (quarterly gross, i.e. ~8% a year), a=1.01, R=1.02, π^S=1.00, ξ=1.01, velocity 9.79, h=0.30.
- Exogenous AR(1) persistence: ρ_R*=0.98, ρ_y*=0.88, ρ_π*=0.25, ρ_pCo*=0.43, ρ_pCL*=0.75, ρ_pF*=0.57, ρ_yCo=0.83, ρ_yCL=0.86, ρ_g=0.47, ρ_πFVA=0.68.
- Exogenous shock s.d.: R* 0.00 (as printed), y* 0.01, π* 0.04, pCo* 0.08, pCL* 0.06, pF* 0.04, yCo 0.12, yCL 0.04, g 0.02, πFVA 0.01.
- β, κ, ψ2, o*, ξ̄ and b* are not reported. They must come from steady-state restrictions or be set by me. That gets logged in `dsge_deviations.md`.

## Priors (Annex D)

Inverse gamma is written IG, with Dynare's (mean, s.d.) parametrisation; "inf" means Dynare's `inf` s.d. (2 degrees of freedom).

| Parameter | Prior | Mean | S.d. | Mode, Taylor | Mode, McCallum |
|---|---|---|---|---|---|
| ς habits (VARSIGMA) | Beta | 0.70 | 0.10 | 0.77 | 0.73 |
| ψ1 debt elasticity of premium (PSI1) | IG | 0.005 | inf | 0.01 | 0.02 |
| η_CX | Normal | 0.55 | 0.10 | 0.59 | 0.60 |
| η_CD | Normal | 1.20 | 0.30 | 2.09 | 2.13 |
| η_CL | Normal | 2.00 | 0.05 | 2.17 | 2.17 |
| η_I | Normal | 1.20 | 0.30 | 1.34 | 1.40 |
| η* (ETA_STAR) | IG | 1.00 | 0.10 | 1.04 | 1.14 |
| γ invest. adj. cost (GAMA) | Normal | 4.00 | 1.00 | 4.00 | 3.71 |
| θ_W | Beta | 0.75 | 0.10 | 0.80 | 0.82 |
| ϑ_W | Beta | 0.50 | 0.10 | 0.51 | 0.51 |
| θ_H | Beta | 0.75 | 0.10 | 0.89 | 0.90 |
| ϑ_H | Beta | 0.50 | 0.10 | 0.47 | 0.48 |
| θ_H* | Beta | 0.75 | 0.10 | 0.26 | 0.32 |
| ϑ_H* | Beta | 0.50 | 0.10 | 0.42 | 0.41 |
| θ_F | Beta | 0.70 | 0.10 | 0.73 | 0.68 |
| ϑ_F | Beta | 0.50 | 0.10 | 0.49 | 0.50 |
| θ_CL | Beta | 0.70 | 0.10 | 0.81 | 0.81 |
| ϑ_CL | Beta | 0.50 | 0.10 | 0.38 | 0.34 |
| ρ_R | Beta | 0.75 | 0.10 | 0.81 | n/a |
| α_π | Normal | 1.50 | 0.20 | 1.76 | n/a |
| α_y | IG | 0.30 | 0.10 | 0.27 | n/a |
| α_πS | IG | 0.50 | 0.20 | 0.28 | n/a |
| MR_π | IG | 0.95 | 0.20 | n/a | 0.98 |
| MR_y | IG | 0.50 | 0.20 | n/a | 0.43 |
| MR_πS | IG | 0.20 | 0.05 | n/a | 0.36 |
| MR_vel | IG | 0.50 | 0.20 | n/a | 0.44 |
| φ_m (Taylor money demand) | not in Annex D | n/a | n/a | 0.30 | n/a |
| φ_co0 | Normal | −0.40 | 0.05 | n/a | −0.32 |
| φ_coR | Normal | 0.30 | 0.05 | n/a | 0.27 |
| φ_coS | Normal | 0.30 | 0.05 | n/a | 0.22 |
| φ_ecR | Normal | −0.10 | 0.05 | n/a | −0.23 |
| φ_ecY | Normal | 0.40 | 0.10 | n/a | 0.51 |
| φ_ecπ | Normal | 0.50 | 0.30 | n/a | 0.68 |
| ρ_v, ρ_u, ρ_z, ρ_zeta, ρ_zeta2, ρ_nu, ρ_ls | Beta | 0.75 | 0.10 | see Table 3 | |
| ρ_a | Beta | 0.375 | 0.10 | 0.36 | 0.36 |
| eps_v, u, z, a, zeta, zeta2, eR, nu, ls | IG | 0.10 | inf | see Table 3 | |
| eps_eos_H, eos_F, eos_CL | IG | 0.50 | inf | 1.83 / 1.33 / 5.67 | 2.54 / 0.93 / 5.51 |

Annex D gives a prior for α_πS of 0.5 (0.2), while the text reports a mode of 0.30 and Table 2 reports 0.28. φ_m has a reported mode but no prior. Table 3 modes (Taylor / McCallum): ρ_u 0.56/0.50, ρ_z 0.47/0.60, ρ_a 0.36/0.36, ρ_zeta 0.82/0.86, ρ_nu 0.91/0.83, ρ_ls 0.50/0.48; eps_v 0.06/0.05, eps_u 0.15/0.16, eps_z 0.06/0.06, eps_a 0.05/0.05, eps_zeta 0.17/0.15, eps_eR 0.20/1.69, eps_nu 0.23/0.18, eps_ls 0.32/0.38, eps_zeta2 1.02/1.15.

## Results to benchmark against

- Log-likelihood (absolute value), Table 4: Taylor 2066, McCallum 2022.
- Asymptotic FEVD of core ("exclusión") inflation, Taylor model (Table 6): exchange rate (ζ2) 29%, F mark-up 19%, R* 15%, CL mark-up 12%, p^F* 8%, investment 4%, monetary 3%, country risk 2%, H mark-up 2%, transitory TFP 2%, partner inflation 1%, labour supply 1%, other 2%. In the McCallum model, monetary is 13% and money demand 15%.
- Estimation (p. 34, fn. 15): mode with csminwel. MH is used only for the IRF bands in Annex F. The paper reports no MH convergence diagnostics.
