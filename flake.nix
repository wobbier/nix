{
  description = "A very basic flake";

  inputs = {
    nixpkgs.url = "github:nixos/nixpkgs/nixos-unstable";
    home-manager.url = "github:nix-community/home-manager";
    home-manager.inputs.nixpkgs.follows = "nixpkgs";
    #dolphin-overlay.url = "github:rumboon/dolphin-overlay";
    archon.url = "github:wobbier/archon-nix";
    archon.inputs.nixpkgs.follows = "nixpkgs";
    raiderio-client.url = "github:wobbier/raiderio-client";
    raiderio-client.inputs.nixpkgs.follows = "nixpkgs";
    huemungus.url = "github:wobbier/huemungus";
    huemungus.inputs.nixpkgs.follows = "nixpkgs";
    spicetify-nix.url = "github:Gerg-L/spicetify-nix";
    spicetify-nix.inputs.nixpkgs.follows = "nixpkgs";
    #unreal-engine.url = "github:BridgerB/unreal-engine";
    #odysseus.url = "github:pewdiepie-archdaemon/odysseus/pull/2568/head";
    #odysseus.inputs.nixpkgs.follows = "nixpkgs";
  };

  outputs = { self, nixpkgs, archon, raiderio-client, spicetify-nix, huemungus, ... } @ inputs: #dolphin-overlay, odysseus, unreal-engine
  let
    system = "x86_64-linux";
  in {
    nixosConfigurations.danktank = nixpkgs.lib.nixosSystem {
      inherit system;

      specialArgs = {
        inherit inputs;
      };
      modules = [
        ./configuration.nix
        ./hosts/danktank/danktank.nix
        #./modules/odysseus.nix
        {
          environment.systemPackages = [
            archon.packages.${system}.archon
            raiderio-client.packages.${system}.raiderio-client
            huemungus.packages.${system}.huemungus
            #unreal-engine.packages.${system}.unreal-engine
          ];

          ##nixpkgs.overlays = [
          ##  dolphin-overlay.overlays.default
          ##];
        }
      ];
    };

    nixosConfigurations.dankbook = nixpkgs.lib.nixosSystem {
      inherit system;

      specialArgs = {
        inherit inputs;
      };

      modules = [
        ./configuration.nix
        ./hosts/dankbook/dankbook.nix
      ];
    };

    nixosConfigurations.nucc = nixpkgs.lib.nixosSystem {
      inherit system;

      specialArgs = {
        inherit inputs;
      };

      modules = [
        ./configuration.nix
        ./hosts/nucc/nucc.nix
      ];
    };

    nixosConfigurations.virtualdank = nixpkgs.lib.nixosSystem {
      inherit system;

      specialArgs = {
        inherit inputs;
      };

      modules = [
        ./configuration.nix
        ./hosts/virtualdank/virtualdank.nix
      ];
    };
  };
}
