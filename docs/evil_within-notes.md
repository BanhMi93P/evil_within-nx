# The Evil Within (`evil_within-nx`) — Port Notes

## 1. Executable & Patch Identity
- **Executable:** `Default.xex` (`Zwei.exe` internal name, USA disc)
- **Title ID:** `425307F4`
- **Media ID:** `32232F34`
- **D3D Library:** `D3D9LTCG` (`2.0.21256.16384`)
- **Base Version -> Patched Version:** `0.0.0.1` -> `0.0.5.1` (`Default.xexp`, Title Update 5, Filetime `2015-05-28 05:30:49 UTC`)
- **Loaded Image Range:** `0x82000000 + 0x1B90000` (`out/renut_image.bin`), code range `0x82450000 - 0x836FDA4C`
- **RO Data Folding Range (`ro_constants.py`):** `0x82000600 - 0x823BC550` (`504` XEX import records)

## 2. Code Generation & Static Audits (Milestone 1)
- **TU5 Application:** Confirmed in `out/codegen.log` (`XEX patch applied successfully: base version: 0.0.0.1, new version: 0.0.5.1`).
- **Initial Unresolved Calls (`2`):**
  - `0x832431B8` (`size = 0x78`): trailing 2-instruction loop-back block (`0x83243228..0x8324322C -> 0x832431F8`) after tail call `b 0x824B0CB8`.
  - `0x832479F0` (`size = 0x70`): trailing 2-instruction loop-back block (`0x83247A58..0x83247A5C -> 0x83247A2C`) after `blr`.
- **Overrides (`342` entries in `app/overrides.toml`):**
  - `2` manual function boundary declarations (`0x832431B8`, `0x832479F0`)
  - `166` pointer-discovered functions accepted by `tools/pointer_fixpoint.py` (pass 1: `186` candidates across `37,453` gaps; pass 2: fixpoint)
  - `174` gap-discovered functions accepted by `tools/gap_sweep.py` (pass 1: `7,859` candidates across `37,429` gaps; pass 2: fixpoint)
- **`built_ptr_scan.py`:** Reported `113` remaining `lis`/`addi` built-pointer candidates (before `pointer_fixpoint` / `gap_sweep`; review during Milestone 2 if an indirect call hits an unregistered fragment).
- **`switch_check.py`:** `491` generated switches (`998` indirect `bctr`); `0` truncated, `0` wrong targets, `0` missed, `0` table jumps with no generated code, `2` no-bound-in-code switches (`sub_82886408` with 25 cases, `sub_82887E90` with 41 cases).
- **`post_codegen.py`:** Completed cleanly (exit code `0`) over `89,294` functions (`676` generated files): `267,753` direct calls (`444` hooked addresses respected), `383` CAS sites, `20,545` proven flush-mode checks, `14,713` float / `1,020` double / `266` integer / `1,162` vector RO constant folds, `8,785` loop-local regions, `971` leaf-local functions, `3,018` leaf dead store elisions, `10,830` inline tiny leaf candidates (`9,889` call sites inlined), `17` FPSCR-writing files kept with `-ftrapping-math`.
- **Calling-Convention Census & Unsafe-Optimization Guard:**
  - `cc_entry_census.py`: `89,294` functions; `506` read a vector register on entry; `60` call sites read a volatile vector register after a call; `3` pointer-reached hits reading `v62`/`v63` on entry (`0x83134640`, `0x8312B208`).
  - `cc_exit_census.py`: `54,163` indirect call sites; `94` read an `EXIT_DEAD` register after indirect calls (`r0`: 48, `r12`: 22, `v5`: 6, `v13`: 6, `r10`: 5, `r9`: 3, `r8`: 2, `r5`: 2, `v7`/`v10`/`v11`: 1 each).
  - **Action:** Keep `non_volatile_as_local = false`, `elide_lr_stores = false`, `non_argument_as_local = false` in `app/renut_config.toml` until Milestone 2/3 per-function audits.
- **Codegen Warnings to Track:** `Unimplemented: ldbrx/stdbrx` (`0x825825D4..0x82582714`) and `Unexpected float16_4 pack instruction` (`0x8259A640..0x8259A86C`); 8 functions in `0x834C83A0..0x83527740` exceeded `max_file_size_bytes`.

## 3. Complete Offline Shader Harvest (`tools/tew_shader_scan.py`)
- Archive table layout (`0x2294ABCD`): `str_idx` in each 16-byte entry indexes the null-terminated string array (`strings[str_idx]`), not byte offsets.
- Harvested across `133` `.tpr` archives + `renut_image.bin` -> `out/renut_shader_dump/` (`{vs,ps}_<xxh3_64>.bin`):
  - **Base ISO (`80` archives):** `6,883` uncomp + `307` comp = `7,190` OK (`+151` VS, `+347` PS)
  - **TU5 Patch (`4` archives):** `166` uncomp + `0` comp = `166` OK (`+0` VS, `+1` PS)
  - **DLC The Executioner (`5A649DF1`, `10` archives):** `975` uncomp + `57` comp = `1,032` OK (`+6` VS, `+49` PS)
  - **DLC The Consequence (`69DE3800`, `19` archives):** `2,027` uncomp + `177` comp = `2,204` OK (`+14` VS, `+35` PS)
  - **DLC The Assignment (`C640AE6F`, `19` archives):** `1,941` uncomp + `159` comp = `2,100` OK (`+1` VS, `+6` PS)
  - **Total:** `12,692` shader entries (`11,992` uncomp, `700` comp), **`0` failures**, **`172` unique VS + `438` unique PS = `610` unique shaders**.
