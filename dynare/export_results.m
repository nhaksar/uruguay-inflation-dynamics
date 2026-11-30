function export_results(tag, model)
% Export Dynare posterior results for output/dsge/<tag>/ as CSV (read by src/06_dsge_export.py).
  pkg load statistics;
  addpath('/opt/homebrew/opt/dynare/lib/dynare/matlab');
  dynare_config();  % puts Dynare's subfolders (shock_decomposition, ...) on the path
  here = fileparts(mfilename('fullpath'));
  out_dir = fullfile(here, '..', 'output', 'dsge', tag);
  build = fullfile(here, 'build', tag);
  % Dynare keeps results as globals; its own results file is the complete record
  load(fullfile(build, model, 'Output', [model '_results.mat']), 'oo_', 'M_', 'options_', 'estim_params_', 'bayestopt_');
  mh_dir = fullfile(build, model, 'metropolis');

  % ---- parameter table: priors, mode, posterior mean, 90% HPD ----
  names = bayestopt_.name;
  fid = fopen(fullfile(out_dir, 'posterior_params.csv'), 'w');
  fprintf(fid, 'name,prior_shape,prior_mean,prior_sd,p3,p4,p6,p7,mode,post_mean,hpd_low,hpd_high\n');
  for j = 1:numel(names)
    nm = names{j};
    [mode_v, mean_v, lo, hi] = lookup_param(oo_, nm);
    fprintf(fid, '%s,%d,%.10g,%.10g,%.10g,%.10g,%.10g,%.10g,%.10g,%.10g,%.10g,%.10g\n', nm, bayestopt_.pshape(j), ...
            bayestopt_.p1(j), bayestopt_.p2(j), bayestopt_.p3(j), bayestopt_.p4(j), bayestopt_.p6(j), bayestopt_.p7(j), ...
            mode_v, mean_v, lo, hi);
  end
  fclose(fid);

  % ---- MCMC draws per chain (every 10th draw, all draws kept; burn-in dropped in Python) ----
  files = dir(fullfile(mh_dir, sprintf('%s_mh*_blck*.mat', model)));
  nblocks = options_.mh_nblck;
  for b = 1:nblocks
    chain = []; logpo = [];
    k = 1;
    while true
      f = fullfile(mh_dir, sprintf('%s_mh%d_blck%d.mat', model, k, b));
      if ~exist(f, 'file'); break; end
      s = load(f, 'x2', 'logpo2');
      chain = [chain; s.x2]; logpo = [logpo; s.logpo2];
      k = k + 1;
    end
    keep = 1:10:size(chain, 1);
    dlmwrite(fullfile(out_dir, sprintf('draws_chain%d.csv', b)), [logpo(keep) chain(keep, :)], 'precision', '%.8g');
  end
  fid = fopen(fullfile(out_dir, 'draws_columns.csv'), 'w'); fprintf(fid, 'logpost\n'); fprintf(fid, '%s\n', names{:}); fclose(fid);
  % The latest history record describes the last sampling stage (the extension, for two-stage runs).
  histories = dir(fullfile(mh_dir, sprintf('%s_mh_history_*.mat', model)));
  history_ids = cellfun(@(s) sscanf(s, [model '_mh_history_%d.mat']), {histories.name});
  history = load(fullfile(mh_dir, sprintf('%s_mh_history_%d.mat', model, max(history_ids))));
  fid = fopen(fullfile(out_dir, 'mh_info.csv'), 'w');
  fprintf(fid, 'blocks,draws_per_chain,stage_draws,mh_drop,jscale,acceptance_chain1,acceptance_chain2,log_mdd_laplace,log_mdd_mhm\n');
  acc = history.record.AcceptanceRatio;
  mdd = oo_.MarginalDensity;
  laplace = NaN; mhm = NaN;
  if isfield(mdd, 'LaplaceApproximation'); laplace = mdd.LaplaceApproximation; end
  if isfield(mdd, 'ModifiedHarmonicMean'); mhm = mdd.ModifiedHarmonicMean; end
  stage_draws = strjoin(arrayfun(@(d) sprintf('%d', d), history.record.MhDraws(:, 1)', 'UniformOutput', false), ';');
  fprintf(fid, '%d,%d,%s,%.4f,%.4f,%.4f,%.4f,%.6f,%.6f\n', nblocks, size(chain, 1), stage_draws, options_.mh_drop, ...
          options_.mh_jscale, acc(1), acc(end), laplace, mhm);
  fclose(fid);

  % ---- posterior IRFs (mean, median, HPD, deciles) ----
  fid = fopen(fullfile(out_dir, 'irf_posterior.csv'), 'w');
  fprintf(fid, 'variable,shock,horizon,mean,median,hpd_low,hpd_high,d10,d90\n');
  fields = fieldnames(oo_.PosteriorIRF.dsge.Mean);
  for j = 1:numel(fields)
    key = fields{j};
    [var_name, shock] = split_irf_key(key, M_.exo_names);
    m = oo_.PosteriorIRF.dsge.Mean.(key); med = oo_.PosteriorIRF.dsge.Median.(key);
    lo = oo_.PosteriorIRF.dsge.HPDinf.(key); hi = oo_.PosteriorIRF.dsge.HPDsup.(key);
    dec = oo_.PosteriorIRF.dsge.deciles.(key);
    for h = 1:numel(m)
      fprintf(fid, '%s,%s,%d,%.10g,%.10g,%.10g,%.10g,%.10g,%.10g\n', var_name, shock, h - 1, m(h), med(h), lo(h), hi(h), dec(h, 1), dec(h, end));
    end
  end
  fclose(fid);

  % ---- draw-level cumulative IRFs for pass-through ratios (CPI level / exchange-rate level) ----
  irf_files = dir(fullfile(mh_dir, sprintf('%s_IRF_DSGEs*.mat', model)));
  stock = [];
  for j = 1:numel(irf_files)
    s = load(fullfile(mh_dir, irf_files(j).name), 'STOCK_IRF_DSGE');
    stock = cat(4, stock, s.STOCK_IRF_DSGE);
  end
  fid = fopen(fullfile(out_dir, 'irf_draws_cumulative.csv'), 'w');
  fprintf(fid, 'draw,shock,horizon,cum_pi,cum_piS,cum_piH,cum_piF,R,dy_cum\n');
  idx = @(n) find(strcmp(options_.varlist, n));  % STOCK_IRF_DSGE is indexed by the estimation var_list
  for d = 1:size(stock, 4)
    for e = 1:M_.exo_nbr
      cum_pi = cumsum(stock(:, idx('pi_obs'), e, d)); cum_s = cumsum(stock(:, idx('piS_obs'), e, d));
      cum_h = cumsum(stock(:, idx('piH_obs'), e, d));
      if isempty(idx('piF_obs')); cum_f = nan(size(cum_h)); else cum_f = cumsum(stock(:, idx('piF_obs'), e, d)); end
      r = stock(:, idx('R_obs'), e, d); ycum = cumsum(stock(:, idx('dy_obs'), e, d));
      for h = 1:size(stock, 1)
        fprintf(fid, '%d,%s,%d,%.8g,%.8g,%.8g,%.8g,%.8g,%.8g\n', d, M_.exo_names{e}, h - 1, cum_pi(h), cum_s(h), cum_h(h), cum_f(h), r(h), ycum(h));
      end
    end
  end
  fclose(fid);

  % ---- conditional variance decomposition (posterior mean and HPD) ----
  cvd = oo_.PosteriorTheoreticalMoments.dsge.ConditionalVarianceDecomposition;
  fid = fopen(fullfile(out_dir, 'cvd_posterior.csv'), 'w');
  fprintf(fid, 'variable,shock,horizon_q,mean,hpd_low,hpd_high\n');
  for v = fieldnames(cvd.Mean)'
    for e = fieldnames(cvd.Mean.(v{1}))'
      m = cvd.Mean.(v{1}).(e{1}); lo = cvd.HPDinf.(v{1}).(e{1}); hi = cvd.HPDsup.(v{1}).(e{1});
      for h = 1:numel(m)
        fprintf(fid, '%s,%s,%d,%.10g,%.10g,%.10g\n', v{1}, e{1}, cvd.Steps(h), m(h), lo(h), hi(h));
      end
    end
  end
  fclose(fid);

  % ---- historical decomposition at the posterior mean (smoothed shocks) ----
  cd(build);
  options_.parameter_set = 'posterior_mean';
  options_.nograph = true;
  var_list = {'pi_obs'; 'piH_obs'; 'piF_obs'; 'dy_obs'};
  var_list = var_list(cellfun(@(n) any(strcmp(M_.endo_names, n)), var_list));
  [oo_, M_] = shock_decomposition(M_, oo_, options_, var_list, bayestopt_, estim_params_);
  sd = oo_.shock_decomposition;  % endo x (exo + 2) x T : shocks, initial values, smoothed variable
  fid = fopen(fullfile(out_dir, 'historical_decomposition.csv'), 'w');
  fprintf(fid, 'variable,component,t,value\n');
  labels = [M_.exo_names(:)', {'initial_values', 'smoothed'}];
  for v = 1:numel(var_list)
    i = find(strcmp(M_.endo_names, var_list{v}));
    for c = 1:size(sd, 2)
      for t = 1:size(sd, 3)
        fprintf(fid, '%s,%s,%d,%.10g\n', var_list{v}, labels{c}, t, sd(i, c, t));
      end
    end
  end
  fclose(fid);
  fprintf('exported %s\n', tag);
end

function [mode_v, mean_v, lo, hi] = lookup_param(oo_, nm)
  mode_v = NaN; mean_v = NaN; lo = NaN; hi = NaN;
  nm = regexprep(nm, '^stderr ', '');  % shock standard deviations are listed as 'stderr e_x'
  for grp = {'parameters', 'shocks_std', 'measurement_errors_std'}
    g = grp{1};
    if isfield(oo_.posterior_mode, g) && isfield(oo_.posterior_mode.(g), nm)
      mode_v = oo_.posterior_mode.(g).(nm);
      mean_v = oo_.posterior_mean.(g).(nm);
      lo = oo_.posterior_hpdinf.(g).(nm); hi = oo_.posterior_hpdsup.(g).(nm);
    end
  end
end

function [var_name, shock] = split_irf_key(key, exo_names)
  for e = 1:numel(exo_names)
    suffix = ['_' exo_names{e}];
    if numel(key) > numel(suffix) && strcmp(key(end - numel(suffix) + 1:end), suffix)
      var_name = key(1:end - numel(suffix)); shock = exo_names{e}; return;
    end
  end
  error('export_results: cannot split IRF key %s', key);
end
