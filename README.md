<p align="center">
  <a href="https://ko-fi.com/banhmi93p"><img src="https://ko-fi.com/img/githubbutton_sm.svg" alt="Support me on Ko-fi"></a>
</p>

<div align=center>

<img src="tools/switch/icon/icon.jpg" alt="The Evil Within" width="30%">

</div>

<h1 align=center>The Evil Within — Nintendo Switch (deko3d)</h1>

<p align=center>Static recompilation of <b>The Evil Within (Xbox 360, TU5)</b> running natively on Nintendo Switch via <b>ReXGlue</b> and <b>reNut's deko3d backend</b> (<code>evil_within-nx.nro</code>) with built-in TU5 & DLC STFS installer, PGO+LTO optimization, and precompiled Maxwell shaders.</p>

> [!NOTE]
> **You need your own copy of the game.** This repository contains no game files, no decrypted executables, no shaders compiled from copyrighted sources beyond runtime shader cache keys, and no recompiled code generated from the game. Everything derived from your copy is generated on your own PC when building.

---

## Table of Contents

1. [How to Install](#how-to-install)
2. [Sphaira 39-Bit NSP Forwarder & 4-Core Unlock](#sphaira-39-bit-nsp-forwarder--4-core-unlock)
3. [Title Update (TU5) & Optional DLC Installer](#title-update-tu5--optional-dlc-installer)
4. [Verified File Sizes & Checksums](#verified-file-sizes--checksums)
5. [Controls (Optimized for Nintendo Switch)](#controls-optimized-for-nintendo-switch)
6. [In-Game Settings Menu & Graphics Options](#in-game-settings-menu--graphics-options)
7. [Performance, Clocks & Recommended Overclock](#performance-clocks--recommended-overclock)
8. [How It Works](#how-it-works)
9. [Build](#build)
10. [Contributors](#contributors)
11. [Legal](#legal)

---

## How to Install

> [!IMPORTANT]
> **Required Xbox 360 Game Version:** You must use the exact matching retail release listed below — other regional editions (e.g. European/PAL, Japanese/Biohazard, German) have different `Media ID` / `default.xex` / TU5 binaries and will **not** work:
> - **Release / Region:** `The Evil Within (USA) (En,Fr,Es)` — Xbox 360 Retail, **NTSC-U (`0x000000FF`)**
> - **Title ID:** `425307F4`
> - **Media ID:** `32232F34`
> - **Base Executable:** `default.xex` (Base `0.0.0.1`)
> - **Required Title Update:** **Title Update 5 (TU5)** — `tu00000001_00000000` (`425307F4`)
>
> Verify your files against [Verified File Sizes & Checksums](#verified-file-sizes--checksums) below.

Extract the release package to the root of your Switch SD card (`sdmc:/`), then copy your extracted Xbox 360 **The Evil Within (USA) (En,Fr,Es)** game files into `sdmc:/switch/evil_within-nx/game/` (or `game_root/`):

```text
sdmc:/switch/evil_within-nx/
  evil_within-nx.nro         <- Main recompiled Nintendo Switch executable (PGO + LTO Release)
  evil_within-nx.toml        <- Release settings (tuned defaults, file logging & profiling OFF)
  deko3d_shaders.bin         <- Precompiled Maxwell DKSH shader cache (48,729 variants)
  game/                      <- Your extracted Xbox 360 TEW dump (default.xex, base/, virtualtextures/, ...)
  update/                    <- Required TU5 STFS package (tu00000001_00000000) or extracted Default.xexp + patch/
  dlc/                       <- Optional: place raw Xbox 360 TEW STFS DLC packages here
```

> [!NOTE]
> The release `evil_within-nx.toml` disables file logging and CPU/GPU/stack profiling (`log_level = "off"`, `banjo_show_profiler = false`, `banjo_cpu_profiler = false`, `banjo_stall_watch_seconds = 0`, `switch_profile_stacks = false`, `switch_perf_count_calls = false`, `renut_gpu_profile = 0`) for zero SD card logging overhead during gameplay. If you previously ran a test build, delete any old `logs/` or `pgo/` folders inside `sdmc:/switch/evil_within-nx/`.

---

## Sphaira 39-Bit NSP Forwarder & 4-Core Unlock

**Album applet mode does not have enough memory.** Launch the port via a **39-bit NSP forwarder created with Sphaira** (recommended — unlocks 4-core CPU mode) or full-RAM Title Takeover (`R` + launch any installed game -> hbmenu, 3 cores).

### Step-by-Step Sphaira Setup (39-Bit + 4-Core Unlock)

1. Open **Sphaira** on your Nintendo Switch (via Title Takeover or Homebrew Menu).
2. Navigate to `sdmc:/switch/evil_within-nx/` and select `evil_within-nx.nro`.
3. Open **Options -> Install Forwarder** (NSP forwarder creator):
   - Make sure **39-bit address space** is enabled (default in current Sphaira forwarder builder; required for Xbox 360 memory mapping).
   - Set the title name (e.g. `The Evil Within`) and install to your Home Menu.
4. **Activate 4-Core Mode (Two-Launch Flow):**
   - `evil_within-nx.toml` runs with `four_core_mode = true` by default (`banjo_system_core_xma = true`, `banjo_system_core_uam = true`).
   - **1st launch:** Start the forwarder from the Home Menu. The runtime detects its forwarder Title ID and automatically writes `sdmc:/atmosphere/contents/<ForwarderTitleID>/exefs/main.npdm` granting access to CPU Cores `0–3`.
   - **Close and relaunch once:** Exit the app and launch the forwarder a **2nd time** so Atmosphère loads the newly written `main.npdm`.
   - All launches from the 2nd launch onward run across **4 CPU cores** (Cores `0–2` handle Main Game, MegaTexture streaming, and Render threads; Core `3` handles XMA audio decoding and background `uam` work).
   - *Note:* If you run through standard hbmenu / Title Takeover instead of a Sphaira forwarder, the port still boots cleanly in 3-core mode.

---

## Title Update (TU5) & Optional DLC Installer

- **Required Title Update:** **Title Update 5 (TU5, Title ID `425307F4`)** — required for executable hooks, stability fixes, and all post-launch DLC support.
- **How to install TU5:** Copy either the raw Xbox 360 TU5 STFS package (`tu00000001_00000000`) OR already-extracted TU5 files (`Default.xexp`, `patch/p1.tpr..p4.tpr`) into `sdmc:/switch/evil_within-nx/update/` (or `Update/`).
- **Optional DLC (`dlc/`):** Drop raw Xbox 360 TEW STFS DLC packages into `sdmc:/switch/evil_within-nx/dlc/`. Supported packs:
  - *The Fighting Chance Pack* (`1903C99F5378E2DCD40994D3AC8D027F563BB33242`)
  - *The Assignment* (`C640AE6FBCF5F31808E6AF24708140F9FE2DC07342`)
  - *The Consequence* (`69DE38002B05CA2F7CF7EB43CE5E9F2E01DF02DE42`)
  - *The Executioner* (`5A649DF1DCE6C0A165032B4A9A3DABCF0BC2D39742`)
- **Automatic on startup:** On boot, a 4-second startup splash and built-in STFS installer automatically unpacks any queued `update/` and `dlc/` STFS packages and deletes the raw STFS files once verified (`tew_keep_stfs = false`) to save SD card space.

---

## Verified File Sizes & Checksums

Use the tables below to verify that your release files and Xbox 360 inputs match the tested build.

### Release Distribution Files (`switch/evil_within-nx/`)

<div align="center">

| File | Size | SHA-256 | MD5 |
| --- | --- | --- | --- |
| `evil_within-nx-v1.1.0.zip` | `160,011,425 B` (`152.60 MiB`) | `0f3092e985eedaaa7aa836fe8d368e3cac34e7693a286687f68912da830127e9` | `c1b6dba9ed79b69f081dbdd44ca1105c` |
| `evil_within-nx.nro` (`PGO+LTO Release`) | `123,371,235 B` (`117.66 MiB`) | `ffb51dad53b7a5741927e23a662a6a27bb34a828e5c488d89e0a884124929349` | `ecb5a88b763ee2948977240feb211ddd` |
| `evil_within-nx.toml` (release defaults, logs OFF) | `2,994 B` | `f0c51db079da63124209f3a75654abd6ff2be6ff150eaead997eea51ce023dc9` | `12f443a531aeb7bd6eef1fc52276ba01` |
| `deko3d_shaders.bin` (`48,729` Maxwell DKSH variants) | `288,772,676 B` (`275.40 MiB`) | `9886c73a55e05dd06004f921b2fcfc8e7d4cd641b14fc330b1c13f7fc26052c7` | `0f66b277fae8845de0e38fcc857628af` |

</div>

### Tested Base Executable (`game/`) & Required Title Update (`update/`)

<div align="center">

| File | Version / ID | Size | SHA-256 | MD5 |
| --- | --- | --- | --- | --- |
| `game/default.xex` | Base `0.0.0.1` (`425307F4` / `32232F34`) | `23,511,040 B` (`22.42 MiB`) | `3f8fa3e6212ebcfcdcab8ac834aced99ed6a9cab45d8e8e698f0ddc2347013bc` | `d4531d5d65be7e8a9ceb7e31c9c276d0` |
| `update/tu00000001_00000000` | Title Update 5 STFS (`425307F4`) | `36,483,072 B` (`34.79 MiB`) | `a4f7ce79454814abb68560050ba2fb8835ed70c4576e52e02591f9921fb046a0` | `d286d628c0882939349786a2cf9c7ffc` |
| `update/Default.xexp` *(extracted TU5)* | Title Update 5 Patch (`425307F4`) | `4,730,880 B` (`4.51 MiB`) | `cc149ca3fca2c8254932d8c142aac0330b686bef939f90dceb9889b64fd6cf3a` | `dbba23a40fbf8aedba3fbf746c6eccf5` |

</div>

---

## Controls (Optimized for Nintendo Switch)

Controls ship with `input_xbox_layout = false`, swapping **`A` ↔ `B`** and **`X` ↔ `Y`** to match Nintendo Switch face buttons naturally across both menus and gameplay:

<div align="center">

| Switch Input | Menu / Pause Screen | In-Game Action |
| --- | --- | --- |
| **`A`** *(Right)* | Confirm / Select | Action / Interact (Match Menu Confirm) |
| **`B`** *(Bottom)* | Back / Cancel | Cancel / Sneak / Sprint *(varies by game preset)* |
| **`X`** *(Top)* | Secondary Prompt | Equip / Inventory / Weapon Wheel |
| **`Y`** *(Left)* | Tertiary Prompt | Reload / Melee |
| **`ZL`** / **`ZR`** | Page / Trigger | Aim / Fire |
| **`L`** / **`R`** | Tab / Bumper | Use / Syringe / Quick-Slot |
| **Left / Right Stick** | Navigation / Camera | Move (Sprint on `LS` click) / Camera |
| **D-Pad** | Navigation | Quick Weapon / Item Slots (`1–4`) |
| **`+` (Plus)** | Pause / Confirm | Pause Menu |
| **`−` (Minus)** | — | Objectives / Status |
| **`+` + `−`** *(Hold together)* | **Open / Close In-Game Settings & Graphics Menu** | **Open / Close In-Game Settings & Graphics Menu** |

</div>

> [!TIP]
> Prefer raw Xbox positional mapping? Set `input_xbox_layout = true` in `evil_within-nx.toml` or change `Controls Layout` live in `+` + `−` -> `Settings`. Custom menu combo options include `(+)+(-)`, `A+B+X+Y+L+R`, `L+R+(-)`, `L+R+(+)`, `ZL+ZR+(-)`, or `L3+R3`.

---

## In-Game Settings Menu & Graphics Options

Hold **`+` + `−`** at any time to open the live overlay menu (saved automatically to `evil_within-nx.toml`).

- **Real-Time Internal Resolution & Upscaling:**
  - `540p (960x540)`, **`600p (1072x603)` *(Release Default)***, or `720p (1280x720)` — switches cleanly in real time on close (`banjo_renut_render_height_handheld` / `_docked`).
  - **Upscaling Filter (`banjo_renut_upscale_filter`):** `Nearest`, `Bilinear`, `FSR Full`, or **`FSR Lite`** *(Release Default)*.
- **Live The Evil Within Engine Graphics Controls (`EvilWithin/Graphics`):**
  - **`Char / NPC Shadows`** (`tew_char_shadows`): `Off`, `256`, **`384 (Default)`**, `512`, `768` — real-time dynamic character shadow resolution.
  - **`World Shadows`** (`tew_env_shadows`): `Off`, **`576 (Default)`** (`576×384`), `768`, `960`, `1152`, `1344` (`1344×896`) — `Off` toggles live; changing atlas resolution requires restart so the shadow atlas buffers reallocate cleanly.
  - **`Lantern Shadow`** (`tew_lantern_shadow`): `On` / **`Off` *(Default)*** — real-time.
  - **`Film Grain`** (`tew_film_grain`): `Off`, `50%`, **`100% (Default)`** — real-time.
  - **`Model LOD (CPU)`** (`tew_lod_down`): **`Default (0)`**, `Medium (1)`, `Low (2)`, `Lowest (3)` — real-time.
  - **`Foliage (CPU/GPU)`** (`tew_foliage`): **`On` *(Default)*** / `Off` — real-time.
  - **`World Props (CPU/GPU)`** (`tew_instances`): **`On` *(Default)*** / `Off` — real-time.
  - **`VFX Particles (CPU/GPU)`** (`tew_vfx`): **`On` *(Default)*** / `Off` — real-time.
  - **`Decals (CPU/GPU)`** (`tew_decals`): **`On` *(Default)*** / `Off` — real-time.
  - **`Glare / Bloom (GPU)`** (`tew_glare`): **`On` *(Default)*** / `Off` — real-time.
  - **`Lighting Blur (GPU)`** (`tew_lpp_blur`): **`On` *(Default)*** / `Off` — real-time.
  - **`MegaTex Speed (CPU)`** (`tew_vt_ppf`): `16 (High)`, `8 (Balanced)`, **`4 (Default)`** — limits virtual texture transcode pages per frame to reduce CPU spikes.
  - *Note on **Letterbox Bars**:* Use The Evil Within's built-in **Options -> Letterbox** toggle directly inside the game menu.
- **Language & Achievements:** Available directly in the `+` + `−` overlay alongside FPS Counter / VSync (`renut_vsync = false` default).
- **LSFG Frame Generation (Optional, On-Switch Compilation):**
  - Place your own legally obtained **`Lossless.dll`** (supports both `<= 3.2.2` SPIR-V and `3.3.0+` DXBC) at **`sdmc:/config/lsfg/Lossless.dll`** (shared across Switch ports) or **`sdmc:/switch/evil_within-nx/lsfg/Lossless.dll`**. `Lossless.dll` and compiled `.dksh` caches are **never** included in this repository or releases.
  - Open **`+` + `−` -> `Settings`** and enable **`Frame generation (LSFG)`** (`30 x2`, `25 x2`, or `20 x2`) and **`LSFG quality`** (`Performance` or `Quality`). On first enable, the Switch automatically compiles the shader cache in the background (~15–25s, fastest while keeping the menu open) through `plume_deko3d`'s existing 8 MB `uam` thread and saves it to `Cache/Deko3D/{Performance,Quality}`.
  - Runs with the **`lsfg_order.h` wave scheduler** (`84 -> 41` compute barriers per frame), **4-slice `PresentWorker`** command memory, low-latency frame pacing (`renut_lsfg_low_latency = true`), **`540p` handheld processing height** (`renut_lsfg_height_handheld = 540`, ~4 ms GPU cost at `Performance` + `1/4` flow), and shows live **`Shown FPS` + `LSFG (X real)`** in the FPS overlay.
  - Requires `ssasr_present_uncompressed = true` (default) and `frame_cap` at `40+` or `Off` (default).

---

## Performance, Clocks & Recommended Overclock

- **Stock Clocks Performance (No Overclock):** With the default release profile (`600p`, `banjo_gpu_boost = true`, 4-core forwarder) at **stock CPU clocks (no overclock)**, gameplay reaches **30+ FPS** in standard areas and stays **mostly stable at 25–30 FPS** across the game, with occasional dips only in certain large/wide open scenes.
- **Automatic Handheld GPU Boost:** `banjo_gpu_boost = true` requests the official Switch **460.8 MHz** handheld GPU profile out of the box (without altering EMC clocks).
- **Recommended Overclock for Extra Stability:** To smooth out frame drops in wide open areas (or when pushing `720p` / higher shadow & MegaTex settings), overclock the **CPU to `1224 MHz` or higher** (`1224–1785 MHz`):

> [!IMPORTANT]
> **Recommended Stable Overclock (Nintendo Switch):**
>
> <div align="center">
>
> | Component | Recommended Clock | Notes |
> | --- | --- | --- |
> | **CPU** | **`1224 MHz+`** *(up to `1785 MHz`)* | Recommended for extra stability in wide/open scenes *(stock clocks already hold ~25–30+ FPS in most areas)* |
> | **GPU** | **`460–768 MHz`** | `460.8 MHz` handheld is enabled automatically via `banjo_gpu_boost = true`; higher clocks give extra headroom for `720p` |
> | **RAM** | **`1331–1600 MHz`** | Optional memory bandwidth headroom for MegaTexture virtual pages & vertex fetch buffers |
>
> </div>

<details>
<summary>Nintendo Switch Overclocking & Voltage Safety Guide (from switch-oc-suite / EOS)</summary>

Higher CPU/GPU/RAM clocks on Switch typically require **Nintendo Switch OC Suite / EOS** or **`sys-clk`**:
- **switch-oc-suite / EOS** (includes undervolt & higher Mariko/Erista clocks): [switch-oc-suite](https://github.com/hanai3Bi/Switch-OC-Suite) / [EOS Overclocking Guide](https://www.switch-eos.org/Guide/Overclocking/)
- **sys-clk:** [RetroNX/sys-clk](https://github.com/retronx-team/sys-clk)

> [!CAUTION]
> **Overclock at your own risk.** Never exceed safe voltage/frequency limits for your Switch revision (Erista vs Mariko / OLED), monitor battery/SoC temperatures, and remember modded consoles risk bans if connected online without protection.

</details>

---

## How It Works

- **Static Recompilation + PGO + LTO (`ultimate-795`):** [ReXGlue](https://github.com/rexglue/rexglue-sdk) statically recompiles **The Evil Within TU5** PowerPC code into ARM64 C++ paired with **`1,865`** register-localized hot functions (`SASRT_HOT_IN_PLACE=ON`), Profile-Guided Optimization (**756 `.gcda` files** built with `devkitA64 r30` GCC `16.1.0` + `libnx 4.12.0`, verified **0 missing / 0 mismatched** across `1,910` renderer/LSFG functions), and **12-job ARM64 LTO**.
- **Hand-Written Native Audio/Core Hooks:** `XAudio` / `XMA` threads promoted onto Core `3` (`banjo_system_core_xma = true`), with clean native audio resampling preventing crackle under load.
- **MegaTexture & Lighting Fixes:** Fixed `R5G6B5` virtual page table decoding, dirty-row texture uploads for MegaTexture tiles, signed Xenos loop constant count handling (fixing 4x darkness & volumetric lighting), and guarded 256-byte fetch-lead boundary checks on triple-buffered `idJointBuffer` skinning draws.
- **Zero-Stall Shader Cache:** `610` Xbox 360 shaders translated offline + **`48,729`** precompiled Maxwell DKSH variants bundled in `deko3d_shaders.bin` (eliminating runtime `uam` shader compile stalls across `720p`, `600p`, and `540p`).

---

## Build

Requires Windows toolchain setup with LLVM Clang, [devkitPro](https://devkitpro.org) (`devkitA64`, `libnx` 4.10.0, `deko3d`), Python 3.11+, and your own legally dumped Xbox 360 copy of **The Evil Within (USA) TU5**. See [docs/building.md](docs/building.md) for base ReXGlue/renut_nx_ultimate_base build documentation.

<div align="center">

| Folder | Contents |
| --- | --- |
| `app/` | TEW runtime hooks, `tew_settings` live graphics menu, `tew_startup_overlay` TU5/DLC STFS installer, reNut deko3d renderer, and codegen configs (`1,865` hot functions) |
| `sdk/` | ReXGlue SDK with Nintendo Switch (Horizon OS) layer, VFS save header lookup fix, and PPC-to-C++ code generator |
| `tools/` | Shader precompiler (`tew_precompile_all_shaders.py`), PGO merge/verify helpers (`pgo_merge.py`, `pgo_profile_check.py`), and asset embedder |
| `dist/` | Clean release template files (`evil_within-nx.toml`, SD quick-start `README.txt`) |
| `docs/` | Porting notes, build guide, and renderer references |

</div>

---

## Contributors

- **[BanhMi93P](https://github.com/BanhMi93P)**

### Upstream Projects & Libraries

- **[ReXGlue SDK](https://github.com/rexglue/rexglue-sdk)** (Tom Clay) & **[Xenia](https://xenia.jp)** — Xbox 360 static recompilation SDK & OS emulation foundation.
- **[reNut (`renut_nx_ultimate_base`)](https://github.com/ChanseyIsTheBest/renut_nx_ultimate_base)**, **[plume](https://github.com/renderbag/plume)**, **[XenosRecomp](https://github.com/hedge-dev/XenosRecomp)** — Direct3D9/Xenos renderer & shader translation.
- **[devkitPro](https://devkitpro.org)**, **[deko3d](https://github.com/devkitPro/deko3d)**, **[uam](https://github.com/devkitPro/uam)**, **[libnx](https://github.com/switchbrew/libnx)** — Nintendo Switch toolchain & Maxwell GPU libraries.
- See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for complete license notices.

---

## Legal

This project has no affiliation with Tango Gameworks, Bethesda Softworks, ZeniMax Media, Microsoft, or Nintendo. This repository contains **no game files, no decrypted executables, no copyrighted assets, and no recompiled game code**. Users must supply their own legally obtained copy of **The Evil Within** for Xbox 360 (plus Title Update 5). Running homebrew on Nintendo Switch requires custom firmware; you are solely responsible for how you use it.

Source code is licensed under **GPL-3.0** ([LICENSE](LICENSE)); the SDK retains its **BSD-3-Clause** license and shader tools keep **MIT** licensing (see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)).
