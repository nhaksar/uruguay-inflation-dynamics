# Literature on Uruguay inflation

One line per paper. "n/r" means the abstract or landing page doesn't report it; the full text was not consulted for that entry. Covariates are listed only where the abstract names them. Sources were checked on 2026-11-29 against IDEAS/RePEc (`bku/doctra` = BCU Documentos de Trabajo, `ude/wpaper` = dECON-FCS-UdelaR), the IMF landing pages and the BCU studies pages.

A search found no indexed CINVE working papers on inflation or pass-through. CINVE publishes monthly *Informe de Inflación* forecasting reports rather than econometric papers, so it gets an entry below as a forecasting source, not as estimated results.

## Core methodological references

| Paper | Use here |
|---|---|
| Galí, J. and Monacelli, T. (2005), "Monetary Policy and Exchange Rate Volatility in a Small Open Economy," *Review of Economic Studies* 72(3): 707–734 | Benchmark SOE DSGE (domestic NKPC, dynamic IS, CPI = domestic + α·Δs, terms of trade tied to relative output, UIP). The model's impact signs supply the SVAR sign restrictions. GM itself estimates no VAR, so the restrictions are derived from its IRFs: they are listed in `config/svar.yaml`, and `report/report.md` sets them next to the estimated GM model's impact responses. |
| Jordà, Ò. (2005), "Estimation and Inference of Impulse Responses by Local Projections," *American Economic Review* 95(1): 161–182 | Local projections: a separate OLS of y_{t+h} on the shock and controls for each h, with HAC (Newey-West) standard errors. |

## Uruguay inflation papers

| Paper | Inst. | Method | Sample | Covariates / observables | Finding |
|---|---|---|---|---|---|
| Basal, Carballo, Cuitiño, Frache, Mourelle, Rodríguez, Rodríguez, Vicente (2016), DT 002-2016 | BCU | Bayesian DSGE, SOE, Taylor and McCallum rule variants | 2005Q2–2014Q4, quarterly | 24 observables (CPI components H/F/CL/FVA, M1', LRM rate, wages, national accounts, partner GDP and prices, LIBOR, EMBI, UYU/USD, commodity prices) | Core-inflation FEVD dominated by exchange-rate (29%), import mark-up (19%) and foreign-rate (15%) shocks; monetary shock 3% (Taylor) vs 13% (McCallum). |
| Frache, Rodríguez (2021), DT 006-2021 | BCU | Bayesian DSGE: Basal et al. plus endogenous pulp, agriculture and meat/dairy production | n/r | n/r | Endogenous commodity production improves the transmission of sectoral shocks compared with the endowment version. |
| Gianelli (2011), DT 008-2011 (also dECON WP 27/11) | BCU / dECON | Semi-structural model, VARs, nonlinear regressions, Kalman filter | n/r (spans pre- and post-mid-1990s) | Fundamentals incl. output gap | Long-run ERPT close to 1. Pass-through speed has fallen since the mid-1990s, as inflation fell and the crawling peg ended. Positive output gap amplifies pass-through. |
| Zacheo, Güenaga (2019), DT 003-2019 | BCU | Bayesian NK model; ERPT conditional on shocks | 2005–2017 | Inflation expectations | ERPT larger after international financial and monetary shocks than after international price shocks. A 1% misalignment of expectations from target doubles ERPT. |
| Cuitiño, Medina, Zacheo (2021), DT 008-2021 | BCU | Medium-scale NK DSGE with imperfect credibility | n/r | n/r | Better fit under imperfect credibility. ERPT is lower for shocks that offset aggregate demand more and when policy is more credible. An FX term in the rule matters more under imperfect credibility. |
| Carballo (2022), DT 001-2022 | BCU | Semi-structural NK model with an expectations-formation equation | n/r | Private-sector expectations, inflation target | Inflation-target and expectations shocks are important in the inflation FEVD. |
| Carballo (2024), DT 004-2024 | BCU | NK GE with imperfect credibility | to 2023 | n/r | Lower credibility means bigger hikes after cost-push shocks. Credibility improved slightly in 2023. |
| Carballo (2026), DT 001-2026 | BCU | Semi-structural NK with endogenous credibility; Taylor vs IFB vs optimal policy | n/r | n/r | High credibility improves the inflation–output frontier. Low credibility raises the cost of disinflation. |
| Licandro, Mello (2014), DT 006-2014 | BCU | Panel data on firm expectations survey | 2009m10–2013m6 | Policy stance, past inflation, exchange rate, expected activity | Policy tightening lowers expectations. Expectations are highly inertial. The exchange rate matters but only slightly. |
| Licandro, Mello (2015), DT 008-2015 | BCU | Panel; news indices on firm expectations updates | n/r | Policy-stance index, news on price controls/heterodox measures | News about heterodox measures moves expectations with the expected sign. |
| Frache, Lluberas (2017), DT 013-2017 (BIS WP 781, 2019) | BCU | Firm survey; wage-round timing as information shock | ~550 firms, 88 months | Wage adjustments, cost expectations | Firms that adjust wages (and so learn past inflation) expect lower inflation and make smaller errors. Disagreement falls in wage-adjustment months. |
| Borraz, Zacheo (2018), DT 007-2018 | BCU | Firm survey incl. subjective probability distributions | 8 years, monthly | n/r | Firms are attentive to current inflation. Firms forecast better than professional forecasters. 1 in 5 forecasts is internally inconsistent. |
| Borraz, Mello (2020), DT 005-2020 | BCU | Dynamic panel on firm survey | 2009–2020 | Knowledge of target/current inflation, tone of BCU communication | Partially informed firms have lower errors and are more sceptical of the target. |
| Mello, Ponce (2020), DT 004-2020 | BCU | Regression of firm expectations on fiscal variables | n/r | Deficit/GDP, macro controls | Higher deficit/GDP goes with higher inflation expectations. |
| Caruso Bloeck, Mello, Ponce (2022), DT 003-2022 | BCU | RCT on firms | ~2021–22 | Information about the monetary framework reform | Treated firms lower inflation expectations by about 0.5 pp, persistent at 6 months. |
| Mello, Ponce, Medina (2023), DT 004-2023 | BCU | Firm survey, 1y vs 2y horizon | n/r | Information source | Firms that get information from the BCU are more likely to forecast convergence to target. |
| Mello, Ponce (2024), DT 005-2024 | BCU | Shock pass-through to firm expectations | n/r | Global energy prices, local fuel pricing policy | Significant pass-through from energy shocks to expectations, depending on the local energy-pricing policy. |
| Mello (2025), DT 009-2025 | BCU | External shocks on the distribution of firm expectations | n/r | Global monetary, risk and USD shocks; peso depreciation | Global tightening lowers the upper tail by about 2 pp. A peso depreciation raises expectations, mostly for non-exporters. The exchange rate is the main channel. |
| Frache, Lluberas, Pedemonte, Turén, IDB WP-1752 | IDB | Firm survey; external shocks | n/r | US monetary shocks | **Unverified (IDB page blocked automated fetch).** Per search snippet: a US tightening lowers Uruguayan firms' inflation and cost expectations. |
| Brum, Carballo, Induni (2013), DT 010-2013 | BCU | Forward-looking Phillips curves with a monetary core | ~30 years to 2013 | Expectations, activity gap, monetary core | Monetary-core growth raises inflation. Expectations and demand channels are identified. |
| Bucacos (2004), DT 002-2004 | BCU | Multivariate cointegration (VECM) | 1986Q1–2003Q4 | Monetary and non-monetary determinants | Money growth explains relatively little of the CPI level. |
| Bucacos (2015), DT 003-2015 | BCU | Two-stage FAVAR | ~1995–2015 | Fed policy, commodity prices, foreign and regional output, RER, housing | Foreign monetary shocks reach Uruguay through commodity prices, regional output and the RER. |
| Bucacos (2017), IDB | IDB | Markov-switching VAR | n/r | Financial conditions | **Unverified (IDB page blocked).** Title only: "Financial Conditions and Monetary Policy in Uruguay: An MS-VAR Approach". |
| Bucacos (2021), DT 001-2021 | BCU | Fiscal-dominance tests; price-level determinants | 1999–2019 | Fiscal deficit, monetary liabilities | Inflation is not purely monetary. Preliminary evidence on fiscal links. |
| Brum Civelli, García-Hiernaux (2020), DT 007-2020 | BCU | FAVARMAX monetary conditions index | 2010–2019 | Rates, money, exchange rate | Builds an MCI to describe the BCU's stance during IT. |
| Capurro et al. (2025), DT 007-2025 | BCU | FAVAR + microsimulation | 2006–2024 | Quintile-specific CPIs | Low-income CPIs respond more to policy shocks (higher tradable weight). Long-run distributional effects are small. |
| Dassatti, García-Cicco, Mello (2026), DT 011-2026 | BCU | Loan-level credit registry | n/r | Bank funding/margins by currency | Policy shocks pass one-for-one to peso funding costs. Quantity effects vary by bank and currency. |
| Licandro, Mello (2012), DT 014-2012 | BCU | Monti-Klein bank models | 2007–2012 | Sectoral peso rates | Pass-through from the policy rate to peso lending rates got stronger after 2010. |
| Ganón (2013), DT 013-2012 | BCU | Reduced-form persistence measures (AR sums, rolling) | 1939–2012 | Headline and exclusion CPI | Documents how inflation persistence changes over time. |
| Cuitiño, Tramontín, Vicente (2011), DT 011-2011 | BCU | Evaluation of core-inflation indicators | 2004m1–2010m12 | n/a | Five indicators (incl. asymmetric trimmed mean) pass all criteria. |
| Carballo (2008), DT 003-2008 | BCU | Generalised dynamic factor model core inflation | n/r | Prices, output, labour, money, finance | Factor-based core inflation measure. |
| Borraz, Licandro, Sola (2013), DT 008-2013 | BCU | Firm survey on price/wage setting | 2013, 300+ firms | n/a | Cost-plus pricing, state-dependent price changes, wages clustered in Jan/Jul, prices adjust quickly to wages. |
| Cubas (2012), DT 011-2012 | BCU | Calibrated DSGE with banks, reserve requirements, FX intervention | calibrated, 2005–2011 | n/a | Observed changes in reserve requirements have minor macro effects. |
| Güenaga (2017), dECON WP 12/17 | dECON | Bayesian semi-structural NK, McCallum rule, partial dollarisation | n/r | Dollar credit, balance-sheet effect | Dollarisation raises the sacrifice ratio (larger output and smaller price response to tightening). |
| Blanchard (2019), dECON WP 02/19 | dECON | Structural demand (random-coefficients logit) | n/r | Retail prices of rice, tomato pulp, flour | Cost-to-price pass-through has a median of 25–86% (Nash-Bertrand). |
| Portillo, Ustyugova (2015), IMF WP/15/170 | IMF | Quarterly projection-type model with money targets in the rule | n/r | n/r | Under money targeting, disinflation to mid-band needs a period of tight conditions. Rigid money targets cause swings in the policy stance. |
| Rabanal, Sbrancia (2024), IMF WP/24/105 | IMF | Medium-scale DSGE with wage indexation | n/r | n/r | Wage indexation makes inflation more persistent after domestic and foreign shocks and changes the policy trade-offs. |
| CINVE *Informe de Inflación* (monthly) | CINVE | Forecasting reports | ongoing | Exchange rate, regional prices | Not peer-reviewed estimates. Reports cite exchange-rate pass-through to tradables and the Argentina price gap as key drivers (e.g. Jul-2023, Feb-2024 issues). |

## Gaps this project fills

- No paper found so far compares DSGE, SVAR and LP pass-through on the same data. Pass-through estimates differ by shock (Zacheo and Güenaga 2019; Cuitiño, Medina and Zacheo 2021), which suggests different identifications will disagree.
- Most DSGE work stops before 2018. The Sept-2020 switch back to a rate instrument (TPM) and the 2022–2024 disinflation are largely unstudied in a structural VAR/LP setting.
