function split_chain(tag, block)
% Make dynare/build/<tag>_chain<block>/ a single-chain copy of dynare/build/<tag>/ holding only chain
% <block> of the stage-1 MCMC, so that chain can be extended in its own Octave process.
% The stage-1 history record (mh_history_0) is cut down to that chain; later history files are dropped.
  here = fileparts(mfilename('fullpath'));
  src = fullfile(here, 'build', tag);
  dst = fullfile(here, 'build', sprintf('%s_chain%d', tag, block));
  if exist(dst, 'dir'); confirm_recursive_rmdir(false, 'local'); rmdir(dst, 's'); end
  copyfile(src, dst);
  mh = fullfile(dst, 'basal', 'metropolis');
  for f = dir(fullfile(mh, 'basal_mh*_blck*.mat'))'
    delete(fullfile(mh, f.name));
  end
  for f = dir(fullfile(mh, 'basal_mh_history_*.mat'))'
    delete(fullfile(mh, f.name));
  end
  copyfile(fullfile(src, 'basal', 'metropolis', sprintf('basal_mh1_blck%d.mat', block)), fullfile(mh, 'basal_mh1_blck1.mat'));
  stage1 = load(fullfile(src, 'basal', 'metropolis', 'basal_mh_history_0.mat'));
  record = stage1.record;
  nblocks = record.Nblck;
  for name = fieldnames(record)'
    v = record.(name{1});
    if isstruct(v) && numel(v) == nblocks
      record.(name{1}) = v(block);
    elseif isnumeric(v) && size(v, 1) == nblocks && nblocks > 1 && ~any(strcmp(name{1}, {'MhDraws', 'ProposalScaleVec', 'ProposalCovariance'}))
      record.(name{1}) = v(block, :);
    elseif isnumeric(v) && isrow(v) && numel(v) == nblocks && nblocks > 1 && ~strcmp(name{1}, 'MhDraws')
      record.(name{1}) = v(block);
    end
  end
  record.Nblck = 1;
  save('-mat7-binary', fullfile(mh, 'basal_mh_history_0.mat'), 'record');
  fprintf('split %s chain %d -> %s\n', tag, block, dst);
end
