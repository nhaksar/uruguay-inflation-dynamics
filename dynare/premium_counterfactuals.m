function premium_counterfactuals(tag, data_file, macros)
% Re-solve an estimated Basal variant at its posterior mean with the premium's debt elasticity (psi1), the
% policy response to depreciation (alphaPiS) and import-price stickiness (thetaF) moved one at a time, and
% write the risk-premium shock's responses to output/dsge/<tag>/premium_counterfactuals.csv.
% Needs the variant's estimation (make dsge) on disk; it runs no mode search or MCMC.
%   e.g. premium_counterfactuals('basal_taylor', 'observables_tbill.m', '-DRULE=1 -DRATE=1')
  pkg load statistics;
  addpath('/opt/homebrew/opt/dynare/lib/dynare/matlab');
  here = fileparts(mfilename('fullpath'));
  point_file = fullfile(here, 'build', tag, 'basal', 'Output', 'basal_mean.mat');
  if ~exist(point_file, 'file')
    error('premium_counterfactuals: %s not found; run make dsge for %s first', point_file, tag);
  end
  model_text = fileread(fullfile(here, 'basal', 'basal.mod'));
  cut = strfind(model_text, '// ---------- estimation');
  if numel(cut) ~= 1
    error('premium_counterfactuals: expected one "// ---------- estimation" marker in basal.mod, found %d', numel(cut));
  end
  build = fullfile(here, 'build', [tag '_counterfactual']);
  if ~exist(build, 'dir'); mkdir(build); end
  fid = fopen(fullfile(build, 'basalcf.mod'), 'w');
  fprintf(fid, '%s', model_text(1:cut - 1));
  fprintf(fid, '%s', fileread(fullfile(here, 'basal', 'premium_counterfactuals.inc')));
  fclose(fid);
  copyfile(fullfile(here, 'common', data_file), fullfile(build, 'basal_data.m'));
  copyfile(point_file, fullfile(build, 'estimated_mode.mat'));
  cd(build);
  eval(sprintf('dynare basalcf %s -I%s nolog', macros, fullfile(here, 'common')));
  out_dir = fullfile(here, '..', 'output', 'dsge', tag);
  copyfile(fullfile(build, 'premium_counterfactuals.csv'), fullfile(out_dir, 'premium_counterfactuals.csv'));
end
