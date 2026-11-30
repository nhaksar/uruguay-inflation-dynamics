function merge_chains(tag)
% Put the two chains extended in dynare/build/<tag>_chain1/ and _chain2/ back into dynare/build/<tag>/
% as blocks 1 and 2, with a history record describing where both chains stopped, ready for a further
% extension or a posterior-only run (MODE=4).
  here = fileparts(mfilename('fullpath'));
  dst = fullfile(here, 'build', tag, 'basal', 'metropolis');
  for pattern = {'basal_mh_history_*.mat', 'basal_mh*_blck*.mat'}
    for f = dir(fullfile(dst, pattern{1}))'
      delete(fullfile(dst, f.name));
    end
  end
  singles = cell(1, 2);
  draws = zeros(1, 2);
  for b = 1:2
    single_dir = fullfile(here, 'build', sprintf('%s_chain%d', tag, b), 'basal', 'metropolis');
    h = load(fullfile(single_dir, 'basal_mh_history_1.mat'));
    if ~h.record.MCMCConcludedSuccessfully
      error('merge_chains: chain %d of %s did not finish', b, tag);
    end
    singles{b} = h.record;
    for k = 1:h.record.LastFileNumber
      src = fullfile(single_dir, sprintf('basal_mh%d_blck1.mat', k));
      if ~exist(src, 'file')
        error('merge_chains: missing %s', src);
      end
      copyfile(src, fullfile(dst, sprintf('basal_mh%d_blck%d.mat', k, b)));
      draws(b) = draws(b) + size(load(src, 'x2').x2, 1);
    end
  end
  if draws(1) ~= draws(2) || singles{1}.LastFileNumber ~= singles{2}.LastFileNumber
    error('merge_chains: chains differ (%d vs %d draws)', draws(1), draws(2));
  end
  stage_start = load(fullfile(here, 'build', [tag '_chain1'], 'basal', 'metropolis', 'basal_mh_history_0.mat'));
  record = singles{1};
  record.Nblck = 2;
  record.AcceptanceRatio = [singles{1}.AcceptanceRatio, singles{2}.AcceptanceRatio];
  record.FunctionEvalPerIteration = [singles{1}.FunctionEvalPerIteration, singles{2}.FunctionEvalPerIteration];
  record.InitialSeeds = [stage_start.record.InitialSeeds, stage_start.record.InitialSeeds];
  for name = {'InitialParameters', 'InitialLogPost', 'LastParameters', 'LastLogPost'}
    record.(name{1}) = [singles{1}.(name{1}); singles{2}.(name{1})];
  end
  record.LastSeeds = [singles{1}.LastSeeds, singles{2}.LastSeeds];
  if isfield(record, 'InefficiencyFactorsPerBlock')
    record = rmfield(record, 'InefficiencyFactorsPerBlock');
  end
  save('-mat7-binary', fullfile(dst, 'basal_mh_history_0.mat'), 'record');
  fprintf('merged %s: 2 chains x %d draws in %d files\n', tag, draws(1), record.LastFileNumber);
end
