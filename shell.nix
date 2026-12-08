let
  pkgs = import (builtins.getFlake "nixpkgs").outPath {};
in
pkgs.python3.withPackages (ps: [ ps.lxml ps.readmdict ])
