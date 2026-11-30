// Appended to basal.mod (in place of its estimation section) by dynare/premium_counterfactuals.m.
// Loads the posterior mean of the estimated variant without searching or sampling, then re-solves the model with one
// parameter at a time moved to an alternative value and records the risk-premium shock's responses.
// The model, priors and data are those of the estimated variant; only the parameters below change.

estimation(datafile=basal_data, mode_compute=0, mode_file=estimated_mode, mh_replic=0, plot_priors=0,
           nograph, lik_init=1);

verbatim;
  cf_base_params = M_.params;
  cf_scenarios = {
    'Estimated (posterior mean)', {};
    'psi1 = 0.01 (paper mode)', {'psi1', 0.01};
    'alphaPiS = 0 (no rate response to depreciation)', {'alphaPiS', 0};
    'thetaF = 0.73 (paper mode)', {'thetaF', 0.73};
    'psi1 = 0.01 and alphaPiS = 0', {'psi1', 0.01, 'alphaPiS', 0}
  };
  cf_fid = fopen('premium_counterfactuals.csv', 'w');
  fprintf(cf_fid, 'scenario,psi1,alphaPiS,thetaF,horizon,cum_pi,cum_piS,cum_piF,R\n');
  cf_estimated = M_.param_names(estim_params_.param_vals(:, 1));
  for cf_s = 1:size(cf_scenarios, 1)
    M_.params = cf_base_params;
    cf_overrides = cf_scenarios{cf_s, 2};
    % e.g. alphaPiS is a Taylor-rule parameter: the McCallum variant declares it but never uses it
    if ~all(ismember(cf_overrides(1:2:end), cf_estimated))
      continue
    end
    for cf_k = 1:2:numel(cf_overrides)
      M_.params(strcmp(M_.param_names, cf_overrides{cf_k})) = cf_overrides{cf_k + 1};
    end
    cf_options = options_;
    cf_options.irf = 12; cf_options.nograph = true; cf_options.noprint = true; cf_options.nomoments = true;
    cf_options.nocorr = true; cf_options.order = 1;
    cf_vars = {'pi_obs'; 'piS_obs'; 'piF_obs'; 'R_obs'};
    [cf_info, cf_oo] = stoch_simul(M_, cf_options, oo_, cf_vars);
    if cf_info(1) ~= 0
      error('premium_counterfactuals: scenario "%s" has no stable solution (Dynare info %d)', cf_scenarios{cf_s, 1}, cf_info(1));
    end
    cf_par = @(name) M_.params(strcmp(M_.param_names, name));
    cf_pi = cumsum(cf_oo.irfs.pi_obs_e_zeta); cf_s_ = cumsum(cf_oo.irfs.piS_obs_e_zeta);
    cf_f = cumsum(cf_oo.irfs.piF_obs_e_zeta); cf_r = cf_oo.irfs.R_obs_e_zeta;
    for cf_h = 1:numel(cf_pi)
      fprintf(cf_fid, '"%s",%.6g,%.6g,%.6g,%d,%.10g,%.10g,%.10g,%.10g\n', cf_scenarios{cf_s, 1}, cf_par('psi1'), ...
              cf_par('alphaPiS'), cf_par('thetaF'), cf_h - 1, cf_pi(cf_h), cf_s_(cf_h), cf_f(cf_h), cf_r(cf_h));
    end
  end
  fclose(cf_fid);
  M_.params = cf_base_params;
end;
