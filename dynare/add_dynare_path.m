function add_dynare_path()
% Put Dynare's matlab/ folder on the Octave path. The Nix dev shell (flake.nix) sets DYNARE_ROOT.
  dynare_root = getenv('DYNARE_ROOT');
  if isempty(dynare_root)
    error('add_dynare_path:unset', ...
          'DYNARE_ROOT is not set. Enter the dev shell first (direnv allow, or nix develop).');
  end
  if ~exist(fullfile(dynare_root, 'dynare.m'), 'file')
    error('add_dynare_path:missing', 'DYNARE_ROOT=%s does not contain dynare.m.', dynare_root);
  end
  addpath(dynare_root);
end
