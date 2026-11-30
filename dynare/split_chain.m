function split_chain(tag, block)
% Make dynare/build/<tag>_chain<block>/ a single-chain copy of dynare/build/<tag>/ holding only chain
% <block> of the MCMC run so far, so that chain can be extended in its own Octave process.
% The latest history record (where the chain stopped, and which draws it kept) is cut down to that chain
% and saved as mh_history_0; the other history files are dropped.
  here = fileparts(mfilename('fullpath'));
  src = fullfile(here, 'build', tag);
  src_mh = fullfile(src, 'basal', 'metropolis');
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
  record = latest_history(src_mh);
  for k = 1:record.LastFileNumber
    copyfile(fullfile(src_mh, sprintf('basal_mh%d_blck%d.mat', k, block)), fullfile(mh, sprintf('basal_mh%d_blck1.mat', k)));
  end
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
  fprintf('split %s chain %d (%d files) -> %s\n', tag, block, record.LastFileNumber, dst);
end

function record = latest_history(mh_dir)
  files = dir(fullfile(mh_dir, 'basal_mh_history_*.mat'));
  if isempty(files)
    error('split_chain: no MH history file in %s', mh_dir);
  end
  ids = cellfun(@(s) sscanf(s, 'basal_mh_history_%d.mat'), {files.name});
  record = load(fullfile(mh_dir, sprintf('basal_mh_history_%d.mat', max(ids)))).record;
end
