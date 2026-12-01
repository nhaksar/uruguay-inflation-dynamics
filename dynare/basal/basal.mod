// Basal, Carballo, Cuitino, Frache, Mourelle, Rodriguez, Rodriguez and Vicente (2016),
// "Un modelo estocastico de equilibrio general para la economia uruguaya", BCU DT 002-2016.
// Stationary equilibrium conditions follow Annex A; every departure is logged in notes/dsge_deviations.md.
// Macro switches (set from the command line, e.g. dynare basal -DRULE=1):
//   RULE   1 = Taylor rule (baseline), 2 = McCallum money-growth rule
//   RATE   1 = T-bill yield observable (baseline), 2 = regime-spliced policy rate (robustness)
//   MODE   1 = posterior mode only, 2 = mode + Metropolis-Hastings + posterior analysis,
//          3 = extend existing chains, 4 = posterior analysis over chains already on disk
//   JSCALE scale of the random-walk proposal in an extension (MODE 3)

@#ifndef RULE
@#define RULE = 1
@#endif
@#ifndef RATE
@#define RATE = 1
@#endif
@#ifndef MODE
@#define MODE = 2
@#endif
@#ifndef NBLOCKS
@#define NBLOCKS = 2
@#endif
@#ifndef POSTERIOR
@#define POSTERIOR = 1
@#endif
@#ifndef RECOVER
@#define RECOVER = 0
@#endif
@#ifndef MH_DROP
@#define MH_DROP = 0.5
@#endif
@#ifndef MH_DRAWS
@#define MH_DRAWS = 100000
@#endif
@#ifndef JSCALE
@#define JSCALE = 0.35
@#endif

var
  // households, wages
  lambda c h hd w mcW wt FW1 FW2 DW piW
  // financial and external
  R Rs xi piS rer bs tb pY y
  // consumption aggregation
  cFVA cX xCD xCF xCL xCH pFVA pX pCD pH pF pCL pHs piFVA
  // investment and capital
  i xIH xIF pI k q rK RL
  // domestic goods H and exported H*
  mcH yH xHs FH1 FH2 ptH DH piH FHs1 FHs2 ptHs DHs piHs
  // meat and dairy CL, imports F
  xCLs yCL FCL1 FCL2 ptCL DCL piCL m yF FF1 FF2 ptF DF piF
  pi g yCo ystar pistar pFstar pCLstar pCostar md vel
@#if RULE == 2
  muM
@#endif
  // exogenous states
  v u z a zeta1 nu ls muH muF muCL
  // observation variables
  dy_obs dc_obs di_obs dg_obs dx_obs pi_obs piH_obs piF_obs piCL_obs piFVA_obs dw_obs
  R_obs Rs_obs piS_obs dm_obs dys_obs pis_obs pFs_obs pCLs_obs pCos_obs;

varexo e_v e_u e_z e_a e_zeta e_R e_nu e_ls e_muH e_muF e_muCL
       e_pFVA e_g e_Rs e_pis e_ys e_pFs e_pCLs e_pCos e_yCo e_yCL;

parameters
  beta sigma phi alpha delta epsH epsHs epsCL epsF epsW
  oCX oCD oCL oI chiCL chiCo sg sCo sxCL hbar velbar xibar psi2
  vs psi1 etaCX etaCD etaCL etaI etaS gama
  thetaW vthW thetaH vthH thetaHs vthHs thetaF vthF thetaCL vthCL
  rhoR alphaPi alphaY alphaPiS phim
  MRpi MRy MRpiS MRvel phico0 phicoR phicoS phiecR phiecY phiecpi
  rho_v rho_u rho_z rho_a rho_zeta rho_nu rho_ls
  rho_Rs rho_pis rho_ys rho_pFs rho_pCLs rho_pCos rho_g rho_pFVA rho_yCo rho_yCL
  sd_Rs sd_pis sd_ys sd_pFs sd_pCLs sd_pCos sd_g sd_pFVA
  abar pibar pisbar Rbar_data Rsbar_data
  me_dy_obs me_dc_obs me_di_obs me_dg_obs me_dx_obs me_pi_obs me_piH_obs me_piF_obs me_piCL_obs
  me_piFVA_obs me_dw_obs me_R_obs me_piS_obs me_dm_obs me_R_splice_obs
  // derived in steady_state_model
  kappa ostar Omega rbsbar gbar yCobar yCLbar mdbar Rbar Rsbar piSbar
  ss_kF ss_kCL ss_kH ss_D ss_A ss_B ss_C;

// ---------- calibration (Annex C; CPI weights from the rebuilt basket, see notes) ----------
sigma = 1; phi = 1; alpha = 0.3; delta = 0.06/4;
epsH = 11; epsHs = 11; epsCL = 11; epsF = 11; epsW = 11;
@#include "cpi_weights.inc"
oI = 0.41; chiCL = 0.70; chiCo = 0.37; sg = 0.13; hbar = 0.30; velbar = 9.79;
xibar = 1; psi2 = 0; beta = 0.9975;
rho_yCo = 0.83; rho_yCL = 0.86;
@#include "calibration_data.inc"
// ---------- initial values for estimated parameters = prior means (Annex D) ----------
vs = 0.7; psi1 = 0.005; etaCX = 0.55; etaCD = 1.2; etaCL = 2; etaI = 1.2; etaS = 1; gama = 4;
thetaW = 0.75; vthW = 0.5; thetaH = 0.75; vthH = 0.5; thetaHs = 0.75; vthHs = 0.5;
thetaF = 0.7; vthF = 0.5; thetaCL = 0.7; vthCL = 0.5;
rhoR = 0.75; alphaPi = 1.5; alphaY = 0.3; alphaPiS = 0.5; phim = 0.3;
MRpi = 0.95; MRy = 0.5; MRpiS = 0.2; MRvel = 0.5;
phico0 = -0.4; phicoR = 0.3; phicoS = 0.3; phiecR = -0.1; phiecY = 0.4; phiecpi = 0.5;
rho_v = 0.75; rho_u = 0.75; rho_z = 0.75; rho_a = 0.375; rho_zeta = 0.75; rho_nu = 0.75; rho_ls = 0.75;

model;
  // ===== households (Annex A) =====
  lambda = 1/(c - vs*c(-1)/a(-1)) - beta*vs*v(+1)/v/(c(+1)*a - vs*c);
  w*mcW = ls*kappa*h^phi/lambda;
  lambda = beta/a*R*v(+1)/v*lambda(+1)/pi(+1);
  lambda = beta/a*Rs*xi*v(+1)/v*piS(+1)*lambda(+1)/pi(+1);
  lambda = beta/a*v(+1)/v*lambda(+1)*RL(+1)/pi(+1);
  // ===== wages: Calvo with indexation to past CPI inflation, steady-state inflation and trend growth =====
  piW = w/w(-1)*a(-1)*pi;
  FW1 = epsW*v*lambda*hd*w*mcW + beta*thetaW*(pi^vthW*pibar^(1-vthW)*abar/piW(+1))^(-epsW)*FW1(+1);
  FW2 = (epsW-1)*v*lambda*hd*w + beta*thetaW*(pi^vthW*pibar^(1-vthW)*abar/piW(+1))^(1-epsW)*FW2(+1);
  wt*FW2 = FW1;
  1 = thetaW*(pi(-1)^vthW*pibar^(1-vthW)*abar/piW)^(1-epsW) + (1-thetaW)*wt^(1-epsW);
  DW = (1-thetaW)*wt^(-epsW) + thetaW*(pi(-1)^vthW*pibar^(1-vthW)*abar/piW)^(-epsW)*DW(-1);
  h = hd*DW;
  // ===== final consumption good: nested CES (CPI = 1) =====
  1 = (1-oCX)*pFVA^(1-etaCX) + oCX*pX^(1-etaCX);
  cFVA = (1-oCX)*pFVA^(-etaCX)*c;
  cX = oCX*pX^(-etaCX)*c;
  pX^(1-etaCD) = oCD*pCD^(1-etaCD) + (1-oCD)*pF^(1-etaCD);
  xCD = oCD*(pCD/pX)^(-etaCD)*cX;
  xCF = (1-oCD)*(pF/pX)^(-etaCD)*cX;
  pCD^(1-etaCL) = oCL*pCL^(1-etaCL) + (1-oCL)*pH^(1-etaCL);
  xCL = oCL*(pCL/pCD)^(-etaCL)*xCD;
  xCH = (1-oCL)*(pH/pCD)^(-etaCL)*xCD;
  log(pFVA) = rho_pFVA*log(pFVA(-1)) + sd_pFVA*e_pFVA;
  piFVA = pFVA/pFVA(-1)*pi;
  // ===== investment and capital =====
  pI^(1-etaI) = (1-oI)*pH^(1-etaI) + oI*pF^(1-etaI);
  xIH = (1-oI)*(pH/pI)^(-etaI)*i;
  xIF = oI*(pF/pI)^(-etaI)*i;
  k = (1-delta)*k(-1)/a(-1) + (1 - gama/2*(i/i(-1)*a(-1) - abar)^2)*u*i;
  pI = q*(1 - gama/2*(i/i(-1)*a(-1) - abar)^2 - gama*(i/i(-1)*a(-1) - abar)*i/i(-1)*a(-1))*u
       + beta/a*v(+1)/v*lambda(+1)/lambda*q(+1)*gama*(i(+1)/i*a - abar)*(i(+1)/i*a)^2*u(+1);
  RL/pi = (rK + q*(1-delta))/q(-1);
  k(-1)/hd = a(-1)*alpha/(1-alpha)*w/rK;
  // ===== domestic goods H (sold at home) and H* (exported), common marginal cost =====
  mcH = rK^alpha*w^(1-alpha)/(alpha^alpha*(1-alpha)^(1-alpha)*z*a^(1-alpha));
  xHs*DHs + (yH - xHs)*DH = z*(k(-1)/a(-1))^alpha*(a*hd)^(1-alpha);
  FH1 = epsH*v*lambda*(yH-xHs)*mcH*muH + beta*thetaH*(piH^vthH*pibar^(1-vthH)/piH(+1))^(-epsH)*FH1(+1);
  FH2 = (epsH-1)*v*lambda*(yH-xHs)*pH + beta*thetaH*(piH^vthH*pibar^(1-vthH)/piH(+1))^(1-epsH)*FH2(+1);
  ptH*FH2 = FH1;
  1 = thetaH*(piH(-1)^vthH*pibar^(1-vthH)/piH)^(1-epsH) + (1-thetaH)*ptH^(1-epsH);
  DH = (1-thetaH)*ptH^(-epsH) + thetaH*(piH(-1)^vthH*pibar^(1-vthH)/piH)^(-epsH)*DH(-1);
  pH/pH(-1) = piH/pi;
  FHs1 = epsHs*v*lambda*xHs*mcH + beta*thetaHs*(piHs^vthHs*pibar^(1-vthHs)/piHs(+1))^(-epsHs)*FHs1(+1);
  FHs2 = (epsHs-1)*v*lambda*xHs*pHs + beta*thetaHs*(piHs^vthHs*pibar^(1-vthHs)/piHs(+1))^(1-epsHs)*FHs2(+1);
  ptHs*FHs2 = FHs1;
  1 = thetaHs*(piHs(-1)^vthHs*pibar^(1-vthHs)/piHs)^(1-epsHs) + (1-thetaHs)*ptHs^(1-epsHs);
  DHs = (1-thetaHs)*ptHs^(-epsHs) + thetaHs*(piHs(-1)^vthHs*pibar^(1-vthHs)/piHs)^(-epsHs)*DHs(-1);
  pHs/pHs(-1) = piHs/pi;
  xHs = ostar*(pHs/rer)^(-etaS)*ystar;
  // ===== meat and dairy (CL): endowment, Calvo pricing at home, marginal cost = world price in pesos =====
  FCL1 = epsCL*v*lambda*xCL*rer*pCLstar*muCL + beta*thetaCL*(piCL^vthCL*pibar^(1-vthCL)/piCL(+1))^(-epsCL)*FCL1(+1);
  FCL2 = (epsCL-1)*v*lambda*xCL*pCL + beta*thetaCL*(piCL^vthCL*pibar^(1-vthCL)/piCL(+1))^(1-epsCL)*FCL2(+1);
  ptCL*FCL2 = FCL1;
  1 = thetaCL*(piCL(-1)^vthCL*pibar^(1-vthCL)/piCL)^(1-epsCL) + (1-thetaCL)*ptCL^(1-epsCL);
  DCL = (1-thetaCL)*ptCL^(-epsCL) + thetaCL*(piCL(-1)^vthCL*pibar^(1-vthCL)/piCL)^(-epsCL)*DCL(-1);
  pCL/pCL(-1) = piCL/pi;
  yCL = (xCL + xCLs)*DCL;
  log(yCL/yCLbar) = rho_yCL*log(yCL(-1)/yCLbar) + 0.04*e_yCL;
  // ===== imported goods F: local-currency Calvo pricing (incomplete short-run pass-through) =====
  FF1 = epsF*v*lambda*yF*rer*pFstar*muF + beta*thetaF*(piF^vthF*pibar^(1-vthF)/piF(+1))^(-epsF)*FF1(+1);
  FF2 = (epsF-1)*v*lambda*yF*pF + beta*thetaF*(piF^vthF*pibar^(1-vthF)/piF(+1))^(1-epsF)*FF2(+1);
  ptF*FF2 = FF1;
  1 = thetaF*(piF(-1)^vthF*pibar^(1-vthF)/piF)^(1-epsF) + (1-thetaF)*ptF^(1-epsF);
  DF = (1-thetaF)*ptF^(-epsF) + thetaF*(piF(-1)^vthF*pibar^(1-vthF)/piF)^(-epsF)*DF(-1);
  pF/pF(-1) = piF/pi;
  m = yF*DF;
  yF = xCF + xIF;
  // ===== export commodities (Co): endowment =====
  log(yCo/yCobar) = rho_yCo*log(yCo(-1)/yCobar) + 0.12*e_yCo;
  // ===== market clearing, balance of payments, country premium =====
  yH = xCH + xIH + g + xHs;
  rer/rer(-1) = piS*pistar/pi;
  y = c + i + g + xHs + xCLs + yCo - m;
  tb = pHs*xHs + rer*pCLstar*xCLs + rer*pCostar*yCo - rer*pFstar*m;
  rer*bs = rer*bs(-1)/(a(-1)*pistar)*Rs(-1)*xi(-1) + tb - (1-chiCo)*rer*pCostar*yCo - (1-chiCL)*rer*pCLstar*xCLs;
  xi = xibar*exp(-psi1*(rer*bs - rbsbar)/rbsbar - psi2*(piS(+1)*piS - piSbar^2)/piSbar^2 + log(zeta1));
  pY*y = c + pI*i + pH*g + tb;
  vel = pY*y/md;
  // ===== monetary policy =====
@#if RULE == 1
  R/Rbar = (R(-1)/Rbar)^rhoR*((pi/pibar)^alphaPi*(y/y(-1))^alphaY*(piS/piSbar)^alphaPiS)^(1-rhoR)*exp(e_R);
  md = Omega*y*R^(-phim)*nu;
@#else
  log(muM/(abar*pibar)) = -MRpi*log(pi/pibar) - MRy*log(y/y(-1)) - MRvel/4*(log(vel) - log(vel(-4)))
                          - MRpiS*log(piS/piSbar) + e_R;
  muM = md/md(-1)*a(-1)*pi;
  log(muM/(abar*pibar)) = phico0*(log(md(-1)/y(-1)) - log(mdbar/STEADY_STATE(y)) + phicoR*log(R(-1)/Rbar) + phicoS*log(piS(-1)/piSbar))
                          + phiecY*(log(y/y(-1)) + log(a(-1)/abar)) + phiecR*log(R/R(-1)) + phiecpi*log(piS/piS(-1)) + log(nu);
@#endif
  // ===== exogenous processes =====
  log(v) = rho_v*log(v(-1)) + e_v;
  log(u) = rho_u*log(u(-1)) + e_u;
  log(z) = rho_z*log(z(-1)) + e_z;
  log(a/abar) = rho_a*log(a(-1)/abar) + e_a;
  log(zeta1) = rho_zeta*log(zeta1(-1)) + e_zeta;
  log(nu) = rho_nu*log(nu(-1)) + e_nu;
  log(ls) = rho_ls*log(ls(-1)) + e_ls;
  log(muH) = e_muH;
  log(muF) = e_muF;
  log(muCL) = e_muCL;
  log(g/gbar) = rho_g*log(g(-1)/gbar) + sd_g*e_g;
  log(Rs/Rsbar) = rho_Rs*log(Rs(-1)/Rsbar) + sd_Rs*e_Rs;
  log(pistar/pisbar) = rho_pis*log(pistar(-1)/pisbar) + sd_pis*e_pis;
  log(ystar) = rho_ys*log(ystar(-1)) + sd_ys*e_ys;
  log(pFstar) = rho_pFs*log(pFstar(-1)) + sd_pFs*e_pFs;
  log(pCLstar) = rho_pCLs*log(pCLstar(-1)) + sd_pCLs*e_pCLs;
  log(pCostar) = rho_pCos*log(pCostar(-1)) + sd_pCos*e_pCos;
  // ===== measurement (data are demeaned; Annex B.1 transformations) =====
  dy_obs = log(y/y(-1)) + log(a(-1)/abar);
  dc_obs = log(c/c(-1)) + log(a(-1)/abar);
  di_obs = log(i/i(-1)) + log(a(-1)/abar);
  dg_obs = log(g/g(-1)) + log(a(-1)/abar);
  dx_obs = log((xHs+xCLs+yCo)/(xHs(-1)+xCLs(-1)+yCo(-1))) + log(a(-1)/abar);
  pi_obs = log(pi/pibar);
  piH_obs = log(piH/pibar);
  piF_obs = log(piF/pibar);
  piCL_obs = log(piCL/pibar);
  piFVA_obs = log(piFVA/pibar);
  dw_obs = log(w/w(-1)) + log(a(-1)/abar) + log(pi/pibar);
  R_obs = log(R/Rbar);
  Rs_obs = log(Rs/Rsbar);
  piS_obs = log(piS/piSbar);
  dm_obs = log(md/md(-1)) + log(a(-1)/abar) + log(pi/pibar);
  dys_obs = log(ystar/ystar(-1));
  pis_obs = log(pistar/pisbar);
  pFs_obs = log(pFstar);
  pCLs_obs = log(pCLstar);
  pCos_obs = log(pCostar);
end;

steady_state_model;
  // prices and returns
  pi = pibar; pistar = pisbar; piS = pibar/pisbar; piSbar = piS;
  a = abar; R = abar*pibar/beta; Rbar = R; xi = xibar; Rs = abar*pisbar/(beta*xibar); Rsbar = Rs; RL = R;
  piH = pibar; piHs = pibar; piCL = pibar; piF = pibar; piFVA = pibar; piW = abar*pibar;
  pH = 1; pF = 1; pCL = 1; pHs = 1; pX = 1; pCD = 1; pFVA = 1; pI = 1; q = 1;
  pFstar = 1; pCLstar = 1; pCostar = 1; ystar = 1;
  rer = (epsF-1)/epsF;
  ptH = 1; ptHs = 1; ptCL = 1; ptF = 1; wt = 1; DH = 1; DHs = 1; DCL = 1; DF = 1; DW = 1;
  v = 1; u = 1; z = 1; zeta1 = 1; nu = 1; ls = 1; muH = 1; muF = 1; muCL = 1;
  // production side
  mcH = (epsH-1)/epsH;
  rK = abar/beta - (1-delta);
  w = (mcH*alpha^alpha*(1-alpha)^(1-alpha)*abar^(1-alpha)/rK^alpha)^(1/(1-alpha));
  hd = hbar; h = hbar;
  k = abar*alpha/(1-alpha)*w/rK*hd;
  i = k*(1 - (1-delta)/abar);
  yH = (k/abar)^alpha*(abar*hd)^(1-alpha);
  // demand side: linear system in c and y given tb = 0, sg, sCo, sCL (see notes/dsge_deviations.md)
  // targets: g/y = sg, Co exports/y = sCo, CL exports/y = sxCL (data), tb = 0
  ss_kF = (1-oCD)*oCX; ss_kCL = oCL*oCD*oCX; ss_kH = (1-oCL)*oCD*oCX;
  ss_D = 1 - sxCL - sCo;
  ss_A = -(ss_kH + rer*ss_kF);
  ss_B = -sg + rer*(sxCL + sCo);
  ss_C = yH - (1 - oI + rer*oI)*i;
  c = -(ss_C + ss_B*yH/ss_D)/(ss_A + ss_B*(1 - ss_kH - ss_kF)/ss_D);
  y = (c*(1 - ss_kH - ss_kF) + yH)/ss_D;
  g = sg*y; gbar = g; yCo = sCo*y; yCobar = yCo; yCL = ss_kCL*c + sxCL*y; yCLbar = yCL;
  cFVA = (1-oCX)*c; cX = oCX*c; xCD = oCD*cX; xCF = (1-oCD)*cX; xCL = oCL*xCD; xCH = (1-oCL)*xCD;
  xIH = (1-oI)*i; xIF = oI*i; yF = xCF + xIF; m = yF;
  xCLs = yCL - xCL; xHs = yH - xCH - xIH - g; tb = 0;
  ostar = xHs/rer^etaS;
  pY = (c + i + g)/y;
  // marginal utility, labour supply scale, wage and price recursions
  lambda = 1/(c - vs*c/abar) - beta*vs/(c*abar - vs*c);
  mcW = (epsW-1)/epsW;
  kappa = w*mcW*lambda/h^phi;
  FW1 = epsW*lambda*hd*w*mcW/(1-beta*thetaW); FW2 = (epsW-1)*lambda*hd*w/(1-beta*thetaW);
  FH1 = epsH*lambda*(yH-xHs)*mcH/(1-beta*thetaH); FH2 = (epsH-1)*lambda*(yH-xHs)/(1-beta*thetaH);
  FHs1 = epsHs*lambda*xHs*mcH/(1-beta*thetaHs); FHs2 = (epsHs-1)*lambda*xHs/(1-beta*thetaHs);
  FCL1 = epsCL*lambda*xCL*rer/(1-beta*thetaCL); FCL2 = (epsCL-1)*lambda*xCL/(1-beta*thetaCL);
  FF1 = epsF*lambda*yF*rer/(1-beta*thetaF); FF2 = (epsF-1)*lambda*yF/(1-beta*thetaF);
  // foreign assets financing profit remittances (tb = 0)
  rbsbar = ((1-chiCo)*rer*yCo + (1-chiCL)*rer*xCLs)/(1/beta - 1);
  bs = rbsbar/rer;
  // money
  md = pY*y/velbar; mdbar = md; vel = velbar;
  Omega = md/(y*R^(-phim));
@#if RULE == 2
  muM = abar*pibar;
@#endif
  dy_obs = 0; dc_obs = 0; di_obs = 0; dg_obs = 0; dx_obs = 0; pi_obs = 0; piH_obs = 0; piF_obs = 0;
  piCL_obs = 0; piFVA_obs = 0; dw_obs = 0; R_obs = 0; Rs_obs = 0; piS_obs = 0; dm_obs = 0;
  dys_obs = 0; pis_obs = 0; pFs_obs = 0; pCLs_obs = 0; pCos_obs = 0;
end;

steady;
check;

shocks;
  var e_pFVA = 1; var e_g = 1; var e_Rs = 1; var e_pis = 1; var e_ys = 1; var e_pFs = 1;
  var e_pCLs = 1; var e_pCos = 1; var e_yCo = 1; var e_yCL = 1;
  // calibrated measurement errors (variance = 10% of each domestic observable's sample variance)
  var dy_obs = me_dy_obs^2; var dc_obs = me_dc_obs^2; var di_obs = me_di_obs^2; var dg_obs = me_dg_obs^2;
  var dx_obs = me_dx_obs^2; var pi_obs = me_pi_obs^2; var piH_obs = me_piH_obs^2; var piF_obs = me_piF_obs^2;
  var piCL_obs = me_piCL_obs^2; var piFVA_obs = me_piFVA_obs^2; var dw_obs = me_dw_obs^2;
  var piS_obs = me_piS_obs^2; var dm_obs = me_dm_obs^2;
@#if RATE == 1
  var R_obs = me_R_obs^2;
@#else
  var R_obs = me_R_splice_obs^2;
@#endif
end;

estimated_params;
  // Annex D.1 deep parameters
  vs, beta_pdf, 0.7, 0.1;
  psi1, inv_gamma_pdf, 0.005, inf;
  etaCX, normal_pdf, 0.55, 0.1;
  etaCD, normal_pdf, 1.2, 0.3;
  etaCL, normal_pdf, 2, 0.05;
  etaI, normal_pdf, 1.2, 0.3;
  etaS, inv_gamma_pdf, 1, 0.1;
  gama, normal_pdf, 4, 1;
  thetaW, beta_pdf, 0.75, 0.1;
  vthW, beta_pdf, 0.5, 0.1;
  thetaH, beta_pdf, 0.75, 0.1;
  vthH, beta_pdf, 0.5, 0.1;
  thetaHs, beta_pdf, 0.75, 0.1;
  vthHs, beta_pdf, 0.5, 0.1;
  thetaF, beta_pdf, 0.7, 0.1;
  vthF, beta_pdf, 0.5, 0.1;
  thetaCL, beta_pdf, 0.7, 0.1;
  vthCL, beta_pdf, 0.5, 0.1;
@#if RULE == 1
  // Annex D.2 Taylor rule
  rhoR, beta_pdf, 0.75, 0.1;
  alphaPi, normal_pdf, 1.5, 0.2;
  alphaY, inv_gamma_pdf, 0.3, 0.1;
  alphaPiS, inv_gamma_pdf, 0.5, 0.2;
@#else
  // Annex D.3 aggregates rule and D.4 money demand
  MRpi, inv_gamma_pdf, 0.95, 0.2;
  MRy, inv_gamma_pdf, 0.5, 0.2;
  MRpiS, inv_gamma_pdf, 0.2, 0.05;
  MRvel, inv_gamma_pdf, 0.5, 0.2;
  phico0, normal_pdf, -0.4, 0.05;
  phicoR, normal_pdf, 0.3, 0.05;
  phicoS, normal_pdf, 0.3, 0.05;
  phiecR, normal_pdf, -0.1, 0.05;
  phiecY, normal_pdf, 0.4, 0.1;
  phiecpi, normal_pdf, 0.5, 0.3;
@#endif
  // Annex D.5 autoregressive coefficients
  rho_v, beta_pdf, 0.75, 0.1;
  rho_u, beta_pdf, 0.75, 0.1;
  rho_z, beta_pdf, 0.75, 0.1;
  rho_a, beta_pdf, 0.375, 0.1;
  rho_zeta, beta_pdf, 0.75, 0.1;
  rho_nu, beta_pdf, 0.75, 0.1;
  rho_ls, beta_pdf, 0.75, 0.1;
  // Annex D.6 shock standard deviations
  stderr e_v, inv_gamma_pdf, 0.1, inf;
  stderr e_u, inv_gamma_pdf, 0.1, inf;
  stderr e_z, inv_gamma_pdf, 0.1, inf;
  stderr e_a, inv_gamma_pdf, 0.1, inf;
  stderr e_zeta, inv_gamma_pdf, 0.1, inf;
  stderr e_R, inv_gamma_pdf, 0.1, inf;
  stderr e_nu, inv_gamma_pdf, 0.1, inf;
  stderr e_ls, inv_gamma_pdf, 0.1, inf;
  stderr e_muH, inv_gamma_pdf, 0.5, inf;
  stderr e_muF, inv_gamma_pdf, 0.5, inf;
  stderr e_muCL, inv_gamma_pdf, 0.5, inf;
end;

varobs dy_obs dc_obs di_obs dg_obs dx_obs pi_obs piH_obs piF_obs piCL_obs piFVA_obs dw_obs
       R_obs Rs_obs piS_obs dm_obs dys_obs pis_obs pFs_obs pCLs_obs pCos_obs;

// ---------- estimation (data file copied to basal_data.m by run_basal.m) ----------
@#if MODE == 1
estimation(datafile=basal_data, mode_compute=4, mh_replic=0, plot_priors=0, nograph, lik_init=1);
@#elseif MODE == 3
// Extension: continue the chains with the covariance of the previous stage's kept draws as the proposal
// (Dynare load_mh_file + use_mh_covariance_matrix), scaled by JSCALE; MH_DROP discards earlier stages.
// RECOVER=1 resumes an extension that was interrupted (Dynare mh_recover), redoing only unfinished chains.
estimation(datafile=basal_data, mode_compute=0, mode_file='basal/Output/basal_mh_mode', load_mh_file,
@#if RECOVER == 1
           mh_recover,
@#endif
           posterior_sampler_options=('use_mh_covariance_matrix',1),
           mh_replic=@{MH_DRAWS}, mh_nblocks=@{NBLOCKS}, mh_drop=@{MH_DROP}, mh_jscale=@{JSCALE}, plot_priors=0, nograph, lik_init=1
@#if POSTERIOR == 1
           , bayesian_irf, irf=12, conditional_variance_decomposition=[2 4 8 40], moments_varendo, smoother, filtered_vars
@#endif
           ) pi_obs piH_obs piF_obs piCL_obs piFVA_obs dy_obs R_obs piS_obs;
@#elseif MODE == 4
// Posterior analysis only, over chains already on disk (e.g. chains extended in separate processes).
estimation(datafile=basal_data, mode_compute=0, mode_file='basal/Output/basal_mh_mode', load_mh_file, mh_replic=0,
           mh_nblocks=2, mh_drop=@{MH_DROP}, plot_priors=0, nograph, lik_init=1,
           bayesian_irf, irf=12, conditional_variance_decomposition=[2 4 8 40], moments_varendo, smoother, filtered_vars)
           pi_obs piH_obs piF_obs piCL_obs piFVA_obs dy_obs R_obs piS_obs;
@#else
estimation(datafile=basal_data, mode_compute=4, mh_replic=@{MH_DRAWS}, mh_nblocks=2, mh_drop=0.5,
           mh_jscale=0.25, plot_priors=0, nograph, lik_init=1, bayesian_irf, irf=12,
           conditional_variance_decomposition=[2 4 8 40], moments_varendo, smoother, filtered_vars)
           pi_obs piH_obs piF_obs piCL_obs piFVA_obs dy_obs R_obs piS_obs;
@#endif
