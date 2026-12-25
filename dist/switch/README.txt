The Evil Within (Xbox 360, TU5, Title ID 425307F4) on Nintendo Switch
=========================================================================

ReXGlue static recompilation running on reNut's deko3d backend (PGO + LTO
release build, precompiled Maxwell shader cache, built-in TU5/DLC STFS
installer). You must provide your own legally dumped copy of The Evil Within
(USA) (En,Fr,Es) for Xbox 360 (Title ID 425307F4, Media ID 32232F34) and
Title Update 5 (TU5).

SD Card Layout
--------------
Extract the release archive to sdmc:/ so files live at:

  sdmc:/switch/evil_within-nx/evil_within-nx.nro   Main program
  sdmc:/switch/evil_within-nx/evil_within-nx.toml  Settings (logs/profiling OFF)
  sdmc:/switch/evil_within-nx/deko3d_shaders.bin   48,729 precompiled shaders
  sdmc:/switch/evil_within-nx/game/                Your extracted TEW ISO files
                                                   (default.xex, base/, etc.;
                                                   game_root/ also supported)
  sdmc:/switch/evil_within-nx/update/              TU5 package (tu00000001_00000000)
                                                   or extracted Default.xexp + patch/
  sdmc:/switch/evil_within-nx/dlc/                 Optional TEW STFS DLC packages

Sphaira 39-Bit NSP Forwarder (4-Core Mode)
------------------------------------------
1. Do not launch from Album applet mode (insufficient RAM).
2. In Sphaira -> Options -> Install Forwarder, create a 39-bit forwarder
   pointing to sdmc:/switch/evil_within-nx/evil_within-nx.nro.
3. Launch once so it writes sdmc:/atmosphere/contents/<TitleID>/exefs/main.npdm,
   then close and relaunch once to enable 4-core CPU mode.

In-Game Menu & Controls
-----------------------
- Nintendo Switch A/B & X/Y layout enabled by default (input_xbox_layout = false).
- Hold (+) + (-) at any time to open the live Settings & Graphics menu
  (540p / 600p / 720p resolution, FSR Lite/Full upscaling, Char/World Shadows,
  Lantern Shadow, Film Grain, LOD, Foliage, Props, VFX, Decals, Glare, LPP Blur,
  MegaTex Speed).
- Letterbox bars are controlled via the game's built-in Options menu.
- Optional LSFG frame generation: place your own Lossless.dll in
  sdmc:/config/lsfg/Lossless.dll or sdmc:/switch/evil_within-nx/lsfg/Lossless.dll,
  then enable Frame generation (LSFG) inside (+) + (-) -> Settings.
  Shaders compile automatically on Switch on first enable.
