{
  description = "Uruguay inflation dynamics: Octave + Dynare 7.1, uv-managed Python";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixpkgs-unstable";
    flake-utils.url = "github:numtide/flake-utils";
  };

  outputs = { nixpkgs, flake-utils, ... }:
    flake-utils.lib.eachDefaultSystem (system:
      let
        pkgs = nixpkgs.legacyPackages.${system};

        slicot = pkgs.callPackage ./nix/slicot.nix { };
        dynare = pkgs.callPackage ./nix/dynare.nix { inherit slicot; };

        # Dynare needs these two Octave Forge packages under Octave; withPackages makes `pkg load` find them.
        octaveEnv = pkgs.octave.withPackages (ps: with ps; [ statistics datatypes ]);
      in
      {
        packages = {
          inherit slicot dynare;
          default = dynare;
        };

        devShells.default = pkgs.mkShell {
          packages = [
            octaveEnv
            dynare
            pkgs.python313
            pkgs.uv
            pkgs.gnumake
          ];

          # dynare/run_model.m and dynare/export_results.m add this to the Octave path.
          DYNARE_ROOT = "${dynare}/lib/dynare/matlab";

          # Let uv manage the project venv but use the Nix-provided interpreter.
          UV_PYTHON = "${pkgs.python313}/bin/python3";
          UV_PYTHON_DOWNLOADS = "never";

          # PyPI wheels (numpy, scipy, pandas) link against libstdc++ and libz, which NixOS does not
          # put on the default loader path.
          LD_LIBRARY_PATH = pkgs.lib.makeLibraryPath [ pkgs.stdenv.cc.cc.lib pkgs.zlib ];
        };

        formatter = pkgs.nixpkgs-fmt;
      });
}
