# NixOS system configuration
# Host: danktank
# Role: personal desktop / gaming workstation

{ config, pkgs, lib, inputs, ... }:

{
  ########################################
  # Imports
  ########################################
  imports = [
    ./hardware-configuration.nix
    ../../modules/common.nix          # shared config
    ../../modules/gaming.nix          # gaming config
    ../../modules/media.nix           # media / desktop apps
    ../../modules/dev.nix             # dev / gamedev tooling
    ../../modules/work.nix            # work config
    ../../users/mitch.nix             # user config
  ];

  ########################################
  # Boot
  ########################################
  boot.loader.grub = {
    enable = true;
    efiSupport = true;
    devices = [ "nodev" ];
    useOSProber = true;
  };

  boot.loader.systemd-boot.enable = false;
  boot.loader.efi.canTouchEfiVariables = true;

  # Latest kernel
  boot.kernelPackages = pkgs.linuxPackages_latest;
  
  fileSystems."/mnt/windows/DNA".options = [
    "nofail"
    "x-systemd.automount"
    "x-systemd.device-timeout=5s"
  ];

  ########################################
  # Networking
  ########################################
  networking.hostName = "danktank";
  networking.networkmanager.dns = "none";
  networking.nameservers = [ "1.1.1.1" "1.0.0.1" "9.9.9.9" ];

  boot.extraModulePackages = with config.boot.kernelPackages; [
    r8125
  ];

  boot.blacklistedKernelModules = [ "r8169" ];

  ########################################
  # Display Manager
  ########################################
  services.displayManager.gdm.enable = lib.mkForce false;
  services.greetd = {
    enable = true;
    settings.default_session = {
      command = "${pkgs.tuigreet}/bin/tuigreet --time --remember --remember-session --cmd start-hyprland";
      user = "greeter";
    };
  };
  # Unlock KWallet with the login password (greetd has no kwallet PAM by default,
  # so every libsecret app - Slack, Chrome, etc. - prompted for the wallet).
  security.pam.services.greetd.kwallet = {
    enable = true;
    package = pkgs.kdePackages.kwallet-pam;
  };

  ########################################
  # Graphics (OpenGL / Nvidia)
  ########################################

  boot.initrd.kernelModules = [
    "nvidia"
    "nvidia_modeset"
    "nvidia_uvm"
    "nvidia_drm"
  ];

  hardware.graphics = {
    enable = true;
    extraPackages = with pkgs; [
      nvidia-vaapi-driver
      libva
      libvdpau
    ];
  };

  services.xserver.videoDrivers = [ "nvidia" ];

  hardware.nvidia = {
    modesetting.enable = true;

    # Nvidia power management. Experimental, and can cause sleep/suspend to fail.
    # Enable this if you have graphical corruption issues or application crashes after waking
    # up from sleep. This fixes it by saving the entire VRAM memory to /tmp/ instead 
    # of just the bare essentials.
    powerManagement.enable = false;

    # Fine-grained power management. Turns off GPU when not in use.
    # Experimental and only works on modern Nvidia GPUs (Turing or newer).
    powerManagement.finegrained = false;

    # Use the NVidia open source kernel module (not to be confused with the
    # independent third-party "nouveau" open source driver).
    # Support is limited to the Turing and later architectures. Full list of 
    # supported GPUs is at: 
    # https://github.com/NVIDIA/open-gpu-kernel-modules#compatible-gpus 
    # Only available from driver 515.43.04+
    open = true;


    # Enable the Nvidia settings menu,
    # accessible via `nvidia-settings`.
    nvidiaSettings = true;

    package = config.boot.kernelPackages.nvidiaPackages.latest;
#    package = config.boot.kernelPackages.nvidiaPackages.mkDriver {
#      version = "610.43.02";
#
#      # Make sure to set these to `lib.fakeHash`
#      # every time you change the version - nix
#      # will trust them, and not redownload the driver.
#      sha256_64bit = "sha256-MDSgVLtM33dS/43CclZMsQVROAS/9TU4lFkBsWyndGM=";
#      openSha256 = "sha256-hP5NVZZ4vGsACHLmUDKq4uckpd/kn1GxCSYnnJfAuBs=";
#      settingsSha256 = "sha256-0YAhufRgjDW+uR+kjaTb154fibpcDw8QowfrucoZsKE=";
#
#      # headless servers only feature, disabling at
#      # the package level because that's one less
#      # hash to define.
#      usePersistenced = false;
#    };
  };

  security.polkit.enable = true;

  # Ambient wallust -> Hue colour daemon. The bridge credential itself lives
  # only in ~/.config/huemungus/config.json (0600, outside the Nix store,
  # never generated from here) since the Nix store is world-readable and
  # that file holds the bridge's application key - only which binary runs
  # and how it's supervised belongs in home-manager.
  home-manager.users.mitch.systemd.user.services.huemungusd = {
    Unit = {
      Description = "Huemungus ambient colour daemon for Philips Hue";
      After = [ "network-online.target" ];
      Wants = [ "network-online.target" ];
    };

    Service = {
      ExecStart = "${inputs.huemungus.packages.${pkgs.system}.huemungus}/bin/huemungusd";
      Restart = "on-failure";
      RestartSec = "5s";
    };

    Install.WantedBy = [ "default.target" ];
  };

  services.ollama = {
    enable = true;
    host = "0.0.0.0";
    # nixpkgs ollama-cuda 0.40.18 misses nvml.h; add cuda_nvml_dev until fixed upstream
    package = pkgs.ollama-cuda.overrideAttrs (old: {
      buildInputs = (old.buildInputs or [ ]) ++ [ pkgs.cudaPackages.cuda_nvml_dev ];
    });
    loadModels = ["qwen3:30b"];
  };

  virtualisation.docker.enable = true;
  users.users.mitch.extraGroups = [ "docker" ];
  hardware.nvidia-container-toolkit.enable = true;
  virtualisation.docker.daemon.settings.features.cdi = true;
#  security.acme = {
#    acceptTerms = true;
#    defaults.email = "mitchdandrews@gmail.com";
#  };
#
#  # php-fpm for open.mitch.gg
#  services.phpfpm.pools.web = {
#    user = "nginx";
#    group = "nginx";
#    settings = {
#      "listen.owner" = "nginx";
#      "listen.group" = "nginx";
#      "pm" = "dynamic";
#      "pm.max_children" = 8;
#      "pm.start_servers" = 2;
#      "pm.min_spare_servers" = 1;
#      "pm.max_spare_servers" = 4;
#    };
#  };
#
#  services.nginx = {
#    enable = true;
#    recommendedProxySettings = true;
#    recommendedTlsSettings = true;
#    recommendedGzipSettings = true;
#    recommendedOptimisation = true;
#
#    virtualHosts = {
#      # RimTwitch EBS (ebs/server.mjs) — not the Vite dev server, which
#      # Twitch never talks to directly.
#      "rimworld.mitch.gg" = {
#        enableACME = true;
#        forceSSL = true;
#        locations."/" = {
#          proxyPass = "http://127.0.0.1:8081";
#          proxyWebsockets = true;
#        };
#      };
#
#    };
#  };

  ########################################
  # Firewall / Networking (optional)
  ########################################
  # Some programs need SUID wrappers, can be configured further or are
  # started in user sessions.
  # programs.mtr.enable = true;
  # programs.gnupg.agent = {
  #   enable = true;
  #   enableSSHSupport = true;
  # };

  # List services that you want to enable:

  # Enable the OpenSSH daemon.
  # services.openssh.enable = true;

  # Open ports in the firewall.
  # networking.firewall.allowedTCPPorts = [ ... ];
  # networking.firewall.allowedUDPPorts = [ ... ];
  # Or disable the firewall altogether.
  # networking.firewall.enable = false;

  ########################################
  # System State Version
  ########################################
  # This value determines the NixOS release from which the default
  # settings for stateful data, like file locations and database versions
  # on your system were taken. It‘s perfectly fine and recommended to leave
  # this value at the release version of the first install of this system.
  # Before changing this value read the documentation for this option
  # (e.g. man configuration.nix or on https://nixos.org/nixos/options.html).
  system.stateVersion = "25.05"; # Did you read the comment?
}
