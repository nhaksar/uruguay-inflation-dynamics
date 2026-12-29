// Appended to basal.mod (in place of its estimation section) by dynare/me_sensitivity.m.
// Scales the calibrated measurement-error variances (10% of each domestic observable's sample variance in
// the baseline) by ME_SCALE, re-finds the posterior mode from the estimated posterior mean, and records the
// mode, the log posterior and the monetary and risk-premium responses at that mode. No MCMC.

verbatim;
  M_.H = M_.H * @{ME_SCALE};
end;

estimation(datafile=basal_data, mode_compute=4, mode_file=estimated_mode, mh_replic=0, plot_priors=0,
           nograph, lik_init=1);

verbatim;
  me_options = options_;
  me_options.irf = 12; me_options.nograph = true; me_options.noprint = true; me_options.nomoments = true;
  me_options.nocorr = true; me_options.order = 1;
  [me_info, me_oo] = stoch_simul(M_, me_options, oo_, {'pi_obs'; 'piS_obs'; 'R_obs'});
  if me_info(1) ~= 0
    error('me_sensitivity: no stable solution at the re-found mode (Dynare info %d)', me_info(1));
  end
  me_par = @(name) M_.params(strcmp(M_.param_names, name));
  me_cum_pi_R = cumsum(me_oo.irfs.pi_obs_e_R); me_R = me_oo.irfs.R_obs_e_R;
  me_cum_pi_z = cumsum(me_oo.irfs.pi_obs_e_zeta); me_cum_s_z = cumsum(me_oo.irfs.piS_obs_e_zeta);
  me_fid = fopen('me_sensitivity_row.csv', 'w');
  fprintf(me_fid, 'me_scale,log_posterior_mode,log_mdd_laplace,psi1,thetaF,thetaH,alphaPi,alphaPiS,rho_zeta,');
  fprintf(me_fid, 'monetary_cpi_12m_per_pp,rp_fx_impact_pct,rp_fx_12m_pct,rp_cpi_12m_pct\n');
  fprintf(me_fid, '%g,%.6f,%.6f,%.6g,%.6g,%.6g,%.6g,%.6g,%.6g,%.6g,%.6g,%.6g,%.6g\n', @{ME_SCALE}, ...
          oo_.posterior.optimization.log_density, ...
          oo_.MarginalDensity.LaplaceApproximation, me_par('psi1'), me_par('thetaF'), me_par('thetaH'), ...
          me_par('alphaPi'), me_par('alphaPiS'), me_par('rho_zeta'), ...
          100 * me_cum_pi_R(4) / (400 * me_R(1)), 100 * me_cum_s_z(1), 100 * me_cum_s_z(4), 100 * me_cum_pi_z(4));
  fclose(me_fid);
end;
