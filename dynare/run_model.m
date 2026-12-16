function run_model(model, tag, data_file, macros)
% Copy <model>.mod to dynare/build/<tag>/, run Dynare with the given macro definitions,
% and save the results for export to output/dsge/<tag>/dynare_results.mat.
%   model: 'basal' or 'gm'; data_file: file in dynare/common/; macros: e.g. '-DRULE=1 -DMODE=2'
  pkg load statistics;
  add_dynare_path();
  here = fileparts(mfilename('fullpath'));
  build = fullfile(here, 'build', tag);
  if ~exist(build, 'dir'); mkdir(build); end
  copyfile(fullfile(here, model, [model '.mod']), fullfile(build, [model '.mod']));
  copyfile(fullfile(here, 'common', data_file), fullfile(build, [model '_data.m']));
  cd(build);
  % console: no MCMC waitbar windows. nixpkgs' Octave on macOS draws them with FLTK, and any FLTK figure
  % makes Octave segfault on exit, which run_all.sh would record as a failed run.
  command = sprintf('dynare %s %s -I%s nolog console', model, macros, fullfile(here, 'common'));
  fprintf('%s\n', command);
  eval(command);
  out_dir = fullfile(here, '..', 'output', 'dsge', tag);
  if ~exist(out_dir, 'dir'); mkdir(out_dir); end
  copyfile(fullfile(build, model, 'Output', [model '_results.mat']), fullfile(out_dir, 'dynare_results.mat'));
end
