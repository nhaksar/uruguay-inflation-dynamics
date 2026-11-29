// Gali and Monacelli (2005, RES) small open economy, canonical log-linear form (Gali 2008, ch. 7),
// estimated on the subset of the Basal et al. observables it can map. Extensions needed to take the
// model to data (each logged in notes/dsge_deviations.md): interest-rate smoothing and responses to
// output growth and depreciation in the rule, a demand shock in the IS curve, a cost-push shock in the
// domestic Phillips curve and a wedge in the risk-sharing (terms-of-trade) condition.

@#ifndef MODE
@#define MODE = 2
@#endif
@#ifndef MH_DRAWS
@#define MH_DRAWS = 100000
@#endif

var y x ybar rbar s piH pi piS R a d cp zeta ystar pistar
    dy_obs pi_obs piH_obs R_obs piS_obs dys_obs pis_obs;
varexo e_a e_d e_cp e_R e_zeta e_ys e_pis;

parameters beta sigma phi alphaO eta theta rhoR phiPi phiY phiS
           rho_a rho_d rho_cp rho_zeta rho_ys rho_pis sd_ys sd_pis
           me_dy_obs me_pi_obs me_piH_obs me_R_obs me_piS_obs;

beta = 0.9975; sigma = 1; phi = 1;
@#include "gm_calibration.inc"
eta = 1.2; theta = 0.75; rhoR = 0.75; phiPi = 1.5; phiY = 0.3; phiS = 0.5;
rho_a = 0.75; rho_d = 0.75; rho_cp = 0.5; rho_zeta = 0.75;

model(linear);
  # omega = sigma*eta + (1-alphaO)*(sigma*eta - 1);
  # sigA = sigma/((1-alphaO) + alphaO*omega);
  # Theta = omega - 1;
  # GammaA = (1+phi)/(sigA+phi);
  # Psi = -Theta*sigA/(sigA+phi);
  # lam = (1-beta*theta)*(1-theta)/theta;
  # kappaA = lam*(sigA+phi);
  ybar = GammaA*a + alphaO*Psi*ystar;
  rbar = -sigA*GammaA*(1-rho_a)*a + alphaO*sigA*(Theta+Psi)*(ystar(+1) - ystar);
  x = y - ybar;
  x = x(+1) - (1/sigA)*(R - piH(+1) - rbar) + d;
  piH = beta*piH(+1) + kappaA*x + cp;
  s = sigA*(y - ystar) + zeta;
  pi = piH + alphaO*(s - s(-1));
  piS = s - s(-1) + piH - pistar;
  R = rhoR*R(-1) + (1-rhoR)*(phiPi*pi + phiY*(y - y(-1)) + phiS*piS) + e_R;
  a = rho_a*a(-1) + e_a;
  d = rho_d*d(-1) + e_d;
  cp = rho_cp*cp(-1) + e_cp;
  zeta = rho_zeta*zeta(-1) + e_zeta;
  ystar = rho_ys*ystar(-1) + sd_ys*e_ys;
  pistar = rho_pis*pistar(-1) + sd_pis*e_pis;
  dy_obs = y - y(-1);
  pi_obs = pi;
  piH_obs = piH;
  R_obs = R;
  piS_obs = piS;
  dys_obs = ystar - ystar(-1);
  pis_obs = pistar;
end;

shocks;
  var e_ys = 1; var e_pis = 1;
  var dy_obs = me_dy_obs^2; var pi_obs = me_pi_obs^2; var piH_obs = me_piH_obs^2;
  var R_obs = me_R_obs^2; var piS_obs = me_piS_obs^2;
end;

estimated_params;
  eta, gamma_pdf, 1.2, 0.3;
  theta, beta_pdf, 0.75, 0.1;
  rhoR, beta_pdf, 0.75, 0.1;
  phiPi, normal_pdf, 1.5, 0.2;
  phiY, inv_gamma_pdf, 0.3, 0.1;
  phiS, inv_gamma_pdf, 0.5, 0.2;
  rho_a, beta_pdf, 0.75, 0.1;
  rho_d, beta_pdf, 0.75, 0.1;
  rho_cp, beta_pdf, 0.5, 0.2;
  rho_zeta, beta_pdf, 0.75, 0.1;
  stderr e_a, inv_gamma_pdf, 0.1, inf;
  stderr e_d, inv_gamma_pdf, 0.1, inf;
  stderr e_cp, inv_gamma_pdf, 0.1, inf;
  stderr e_R, inv_gamma_pdf, 0.1, inf;
  stderr e_zeta, inv_gamma_pdf, 0.1, inf;
end;

varobs dy_obs pi_obs piH_obs R_obs piS_obs dys_obs pis_obs;

@#if MODE == 1
estimation(datafile=gm_data, mode_compute=4, mh_replic=0, plot_priors=0, nograph);
@#else
estimation(datafile=gm_data, mode_compute=4, mh_replic=@{MH_DRAWS}, mh_nblocks=2, mh_drop=0.5,
           mh_jscale=0.4, plot_priors=0, nograph, bayesian_irf, irf=12,
           conditional_variance_decomposition=[2 4 8 40], moments_varendo, smoother)
           pi_obs piH_obs dy_obs R_obs piS_obs;
@#endif
