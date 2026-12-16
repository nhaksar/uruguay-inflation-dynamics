{ lib, stdenv, fetchurl, cmake, gfortran, blas, lapack }:

stdenv.mkDerivation (finalAttrs: {
  pname = "slicot";
  version = "5.9.1";

  src = fetchurl {
    url = "https://github.com/SLICOT/SLICOT-Reference/releases/download/v${finalAttrs.version}/slicot-${finalAttrs.version}.tar.gz";
    hash = "sha256-D4EpM6B1d9uMgNxT/DZjhEEU1DiA9ML7ODYiiR6TFQQ=";
  };

  nativeBuildInputs = [ cmake gfortran ];
  buildInputs = [ blas lapack ];

  # 32-bit integers (no SLICOT_INTEGER8), matching the BLAS/LAPACK that nixpkgs' Octave links against.
  cmakeFlags = [
    "-DBUILD_SHARED_LIBS=ON"
    "-DSLICOT_TESTING=OFF"
  ];

  meta = {
    description = "Fortran subroutines library for systems and control";
    homepage = "https://www.slicot.org/";
    license = lib.licenses.bsd3;
    platforms = lib.platforms.unix;
  };
})
