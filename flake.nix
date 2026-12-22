{
    inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

    outputs = { self, nixpkgs }:
        let
        pkgs = nixpkgs.legacyPackages.x86_64-linux;
        py = pkgs.python314Packages;
    in {
        packages.x86_64-linux.default = py.buildPythonApplication {
            pname = "lite-code-harness";
            version = "0.1.0";
            src = ./.;
            pyproject = true;
            build-system = [ py.hatchling ];
            dependencies = [ ];   # e.g. py.requests
        };
    };
}
