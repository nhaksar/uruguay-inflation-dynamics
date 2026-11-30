function merge_chains(tag)
% Put the two chains extended in dynare/build/<tag>_chain1/ and _chain2/ back into dynare/build/<tag>/
% as blocks 1 and 2, with a history record describing both stages, ready for a posterior-only run (MODE=4).
  here = fileparts(mfilename('fullpath'));
  dst = fullfile(here, 'build', tag, 'basal', 'metropolis');
  for f = dir(fullfile(dst, 'basal_mh_history_*.mat'))'
    delete(fullfile(dst, f.name));
  end
  stage1 = load(fullfile(here, 'build', [tag '_chain1'], 'basal', 'metropolis', 'basal_mh_history_0.mat'));
  singles = cell(1, 2);
  for b = 1:2
    single_dir = fullfile(here, 'build', sprintf('%s_chain%d', tag, b), 'basal', 'metropolis');
    files = dir(fullfile(single_dir, 'basal_mh*_blck1.mat'));
    if numel(files) ~= 1
      error('merge_chains: expected one chain file in %s, found %d', single_dir, numel(files));
    end
    copyfile(fullfile(single_dir, files(1).name), fullfile(dst, sprintf('basal_mh1_blck%d.mat', b)));
    h = load(fullfile(single_dir, 'basal_mh_history_1.mat'));
    if ~h.record.MCMCConcludedSuccessfully
      error('merge_chains: chain %d of %s did not finish', b, tag);
    end
    singles{b} = h.record;
  end
  n1 = size(load(fullfile(dst, 'basal_mh1_blck1.mat'), 'x2').x2, 1);
  n2 = size(load(fullfile(dst, 'basal_mh1_blck2.mat'), 'x2').x2, 1);
  if n1 ~= n2
    error('merge_chains: chain lengths differ (%d vs %d)', n1, n2);
  end
  record = singles{1};
  record.Nblck = 2;
  record.MhDraws = singles{1}.MhDraws;
  record.AcceptanceRatio = [singles{1}.AcceptanceRatio, singles{2}.AcceptanceRatio];
  record.FunctionEvalPerIteration = [singles{1}.FunctionEvalPerIteration, singles{2}.FunctionEvalPerIteration];
  record.InitialSeeds = [stage1.record.InitialSeeds, stage1.record.InitialSeeds];
  for name = {'InitialParameters', 'InitialLogPost', 'LastParameters', 'LastLogPost'}
    record.(name{1}) = [singles{1}.(name{1}); singles{2}.(name{1})];
  end
  record.LastSeeds = [singles{1}.LastSeeds, singles{2}.LastSeeds];
  record.LastFileNumber = 1;
  record.LastLineNumber = n1;
  if isfield(record, 'InefficiencyFactorsPerBlock')
    record = rmfield(record, 'InefficiencyFactorsPerBlock');
  end
  save('-mat7-binary', fullfile(dst, 'basal_mh_history_0.mat'), 'record');
  fprintf('merged %s: 2 chains x %d draws\n', tag, n1);
end
