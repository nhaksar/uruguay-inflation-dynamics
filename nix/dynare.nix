{ lib
, stdenv
, fetchurl
, meson
, ninja
, pkg-config
, flex
, bison
, gfortran
, octave
, boost
, suitesparse
, blas
, lapack
, llvmPackages
, slicot
}:

stdenv.mkDerivation (finalAttrs: {
  pname = "dynare";
  version = "7.1";

  src = fetchurl {
    url = "https://www.dynare.org/release/source/dynare-${finalAttrs.version}.tar.xz";
    hash = "sha256-/dKUqZxnyBII2o1oK/EuaP29p1ASshjYcCpN4WMFik4=";
  };

  patches = lib.optional stdenv.cc.isClang ./dynare-clang-openmp.patch;

  nativeBuildInputs = [ meson ninja pkg-config flex bison gfortran octave ];
  buildInputs = [ boost suitesparse blas lapack slicot ]
    ++ lib.optional stdenv.cc.isClang llvmPackages.openmp;

  mesonFlags = [
    "-Dbuild_for=octave"
    # Proprietary sparse solver; nixpkgs' meson hook would otherwise force every auto feature on.
    "-Dpardiso=disabled"
  ];

  # The test suite runs full Dynare models under Octave and takes hours.
  doCheck = false;

  meta = {
    description = "Platform for handling economic models, particularly DSGE models (Octave build)";
    homepage = "https://www.dynare.org/";
    license = lib.licenses.gpl3Plus;
    platforms = lib.platforms.unix;
  };
})
