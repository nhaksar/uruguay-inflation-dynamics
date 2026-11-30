function me_sensitivity(tag, data_file, macros, scales)
% Re-find an estimated Basal variant's posterior mode with the calibrated measurement-error variances scaled by
% each value in `scales`, starting every search from the same point (the posterior mean), and write one row per
% scale to output/dsge/<tag>/me_sensitivity.csv. Needs the variant's estimation (make dsge) on disk; no MCMC.
%   e.g. me_sensitivity('basal_taylor', 'observables_tbill.m', '-DRULE=1 -DRATE=1', [0.5 1 2])
  pkg load statistics;
  addpath('/opt/homebrew/opt/dynare/lib/dynare/matlab');
  here = fileparts(mfilename('fullpath'));
  start_file = fullfile(here, 'build', tag, 'basal', 'Output', 'basal_mean.mat');
  if ~exist(start_file, 'file')
    error('me_sensitivity: %s not found; run make dsge for %s first', start_file, tag);
  end
  model_text = fileread(fullfile(here, 'basal', 'basal.mod'));
  cut = strfind(model_text, '// ---------- estimation');
  if numel(cut) ~= 1
    error('me_sensitivity: expected one "// ---------- estimation" marker in basal.mod, found %d', numel(cut));
  end
  rows = {};
  for k = 1:numel(scales)
    build = fullfile(here, 'build', sprintf('%s_me_%g', tag, scales(k)));
    if ~exist(build, 'dir'); mkdir(build); end
    fid = fopen(fullfile(build, 'basalme.mod'), 'w');
    fprintf(fid, '%s', model_text(1:cut - 1));
    fprintf(fid, '%s', fileread(fullfile(here, 'basal', 'me_sensitivity.inc')));
    fclose(fid);
    copyfile(fullfile(here, 'common', data_file), fullfile(build, 'basal_data.m'));
    copyfile(start_file, fullfile(build, 'estimated_mode.mat'));
    cd(build);
    eval(sprintf('dynare basalme %s -DME_SCALE=%g -I%s nolog', macros, scales(k), fullfile(here, 'common')));
    lines = strsplit(strtrim(fileread(fullfile(build, 'me_sensitivity_row.csv'))), "\n");
    header = lines{1};
    rows{end + 1} = lines{2};
    cd(here);
  end
  fid = fopen(fullfile(here, '..', 'output', 'dsge', tag, 'me_sensitivity.csv'), 'w');
  fprintf(fid, '%s\n', header);
  fprintf(fid, '%s\n', rows{:});
  fclose(fid);
end
