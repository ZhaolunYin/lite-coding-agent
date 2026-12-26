{
    inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

    outputs = { self, nixpkgs }:
        let
        pkgs = nixpkgs.legacyPackages.x86_64-linux;
        py = pkgs.python314Packages;
    in {
        packages.x86_64-linux.default = py.buildPythonApplication {
            pname = "lite";
            version = "0.2.2";
            src = ./.;
            pyproject = true;
            build-system = [ py.hatchling ];
            dependencies = [ ];   # e.g. py.requests
        };
        devShells.x86_64-linux.default =
            nixpkgs.legacyPackages.x86_64-linux.mkShell {
                packages = with nixpkgs.legacyPackages.x86_64-linux;[
                    uv
                ];
                shellHook = ''
                    exec zsh
                '';
            };
    };
}
