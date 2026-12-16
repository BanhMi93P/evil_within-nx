#!/usr/bin/env python3
"""The Evil Within TU5 (XDK 2.0.21256.16384, D3D9LTCG) D3D9 hook & CDevice audit.

Maps Watch Dogs (same XDK 2.0.21256.16384) D3D9 hooks and state tables to
The Evil Within (`out/renut_image.bin` + `app/generated`), compares argument
registers to detect LTCG-dropped constant arguments, scans CDevice offsets
to confirm XDK 21256 layout, and writes `out/tew_d3d_audit.txt`.

  python tools/tew_d3d_map.py
"""
import collections
import glob
import os
import re
import struct
import sys

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
TEW_ROOT = os.path.dirname(TOOLS_DIR)
WD_ROOT = r"G:\!Project\!port\Watch Dogs\watchdogs-nx"

TEW_IMG = os.path.join(TEW_ROOT, "out", "renut_image.bin")
TEW_GEN = os.path.join(TEW_ROOT, "app", "generated")
WD_IMG = os.path.join(WD_ROOT, "out", "renut_image.bin")
WD_GEN = os.path.join(WD_ROOT, "app", "generated")
WD_HOOKS = os.path.join(WD_ROOT, "app", "src", "renut_engine", "gpu", "d3d", "hooks")
OUT_PATH = os.path.join(TEW_ROOT, "out", "tew_d3d_audit.txt")

BASE = 0x82000000
CODE_LO = 0x82450000
CODE_HI = 0x836FDA4C

# Watch Dogs game-specific hooks (not XDK D3D9)
WD_GAME_HOOKS = {
    "sub_8337D298",  # CConfig::Load
    "sub_8337BD58",  # CConfig::Reload
    "sub_82ECD760",  # CTrafficConfig::OnPostLoad
    "sub_835263D8",  # GetCivilianOptimizationSettings
    "sub_834D12B8",  # CFakeTrafficManager
}

FUNC_RE = re.compile(r"^DEFINE_REX_FUNC\((sub_[0-9A-Fa-f]{8})\)")
COMMENT_RE = re.compile(r"^\s*//\s*(\S.*)$")
CALL_RE = re.compile(r"\b(__imp__\w+|sub_[0-9A-Fa-f]{8})\(ctx,\s*base\)")
DFORM_RE = re.compile(r"^(l[bhwd]z?u?|lha|lwa|st[bhwd]u?|lfs|lfd|stfs|stfd|lmw|stmw)\s+\w+,(-?\d+)\((r\d+)\)")
IMM_RE = re.compile(r"^(li|lis|addi|addis|ori|oris|cmpwi|cmplwi|cmpdi|cmpldi|andi\.|andis\.|xori|subfic|mulli)\s+(?:cr\d,)?[^,]+(?:,[^,]+)?,(-?\d+)$")
RLW_RE = re.compile(r"^(rlwinm|rlwimi|rldicl|rldicr|clrlwi|clrldi|srwi|slwi|srawi)\.?\s+\w+,\w+,(.*)$")


def extract_features(ins_list, calls_list):
    feats = collections.Counter()
    imports = collections.Counter()
    for t in ins_list:
        op = t.split()[0]
        d = DFORM_RE.match(t)
        if d:
            feats[f"{d.group(1)} {d.group(2)}" + ("(r1)" if d.group(3) == "r1" else "")] += 1
            continue
        i = IMM_RE.match(t)
        if i:
            feats[f"{i.group(1)} {i.group(2)}"] += 1
            continue
        r = RLW_RE.match(t)
        if r:
            feats[f"{r.group(1)} {r.group(2)}"] += 1
            continue
        feats[op] += 1
    for c in calls_list:
        if c.startswith("__imp__"):
            imports[c[7:]] += 1
    return feats, imports, len(calls_list), len(ins_list)


def load_funcs(gen_dir, wanted=None):
    out = {}
    files = sorted(glob.glob(os.path.join(gen_dir, "*_recomp.*.cpp")))
    for path in files:
        txt = open(path, encoding="utf-8", errors="replace").read()
        if wanted is not None and not any(w in txt for w in wanted):
            continue
        cur = None
        ins = []
        calls = []
        raw_lines = []
        for line in txt.splitlines():
            m = FUNC_RE.match(line)
            if m:
                if cur is not None:
                    out[cur] = (extract_features(ins, calls), ins, calls, raw_lines)
                name = m.group(1)
                if wanted is not None and name not in wanted:
                    cur = None
                else:
                    cur = name
                    ins, calls, raw_lines = [], [], []
                continue
            if cur is None:
                continue
            if line.startswith("}"):
                out[cur] = (extract_features(ins, calls), ins, calls, raw_lines)
                cur = None
                continue
            raw_lines.append(line)
            cm = COMMENT_RE.match(line)
            if cm:
                t = cm.group(1).strip()
                if not t.startswith(("PPC_", "0x", "ERROR", "(tools/")):
                    ins.append(t)
            for c in CALL_RE.findall(line):
                calls.append(c)
        if cur is not None:
            out[cur] = (extract_features(ins, calls), ins, calls, raw_lines)
    return out


def jaccard(a_feat, b_feat):
    fa, ia, _ca, na = a_feat
    fb, ib, _cb, nb = b_feat
    inter = sum((fa & fb).values()) + 3 * sum((ia & ib).values())
    union = sum((fa | fb).values()) + 3 * sum((ia | ib).values())
    s = inter / union if union else 0.0
    if na and nb:
        s *= 0.85 + 0.15 * min(na, nb) / max(na, nb)
    return s


def parse_wd_hooks():
    hooks = []
    seen = set()

    def add(src, kind, sub, label):
        if sub in WD_GAME_HOOKS:
            return
        key = (sub, label)
        if key not in seen:
            seen.add(key)
            hooks.append((src, kind, sub, label))

    pat_hook = re.compile(
        r"(WD_RENUT_HOOK(?:_RAW)?)\s*\(\s*(sub_[0-9A-Fa-f]{8})(?:\s*,\s*([^)]+?))?\s*\)"
        r"(?:[^;\n]*;\s*(?://\s*(.+))?|\s*\{?\s*(?://\s*(.+))?)",
        re.M,
    )
    pat_rs = re.compile(r"WD_RENUT_HOOK_RS\(\s*(sub_[0-9A-Fa-f]{8})\s*,\s*(\d+)\s*\)")
    pat_ss = re.compile(r"WD_RENUT_HOOK_SS\(\s*(sub_[0-9A-Fa-f]{8})\s*,\s*(\d+)\s*\)")
    pat_q = re.compile(r"(WD_D3DQUERY_(?:GETDATA|ISSUE)_HOOK)\(\s*(sub_[0-9A-Fa-f]{8})\s*\)")
    pat_imp = re.compile(r"REX_IMPORT\(\s*__imp__(sub_[0-9A-Fa-f]{8})\s*,\s*([^,]+),")

    for fn in ["device.cpp", "draw.cpp", "resource.cpp", "shader.cpp", "state.cpp"]:
        p = os.path.join(WD_HOOKS, fn)
        txt = open(p, encoding="utf-8", errors="replace").read()
        for m in pat_hook.finditer(txt):
            kind, sub, handler, c1, c2 = m.groups()
            cmt = (c1 or c2 or "").strip()
            label = cmt or (handler.strip() if handler else sub)
            add(fn, kind, sub, label)
        for m in pat_q.finditer(txt):
            kind, sub = m.groups()
            add(fn, kind, sub, kind.replace("WD_", ""))
        for m in pat_imp.finditer(txt):
            sub, alias = m.groups()
            add(fn, "REX_IMPORT", sub, alias.strip())
        for m in pat_rs.finditer(txt):
            sub, idx = m.groups()
            add(fn, "RS", sub, f"SetRenderState[{idx}]")
        for m in pat_ss.finditer(txt):
            sub, idx = m.groups()
            add(fn, "SS", sub, f"SetSamplerState[{idx}]")

    # Watch Dogs device.cpp InitializePresentationParameters & post-init helpers
    add("device.cpp", "CALL", "sub_824F0280", "D3D_InitializePresentationParameters")
    add("device.cpp", "CALL", "sub_824EF8B0", "D3D_PostDeviceInit_824EF8B0")
    return hooks


def analyze_arg_regs(ins_list, raw_lines):
    """Best-effort linear prologue register tracking before first call/branch + CDevice offset scan."""
    arg_r = set()
    arg_f = set()
    written_r = set()
    written_f = set()
    stack_reads = set()
    dev_offsets = set()

    for t in ins_list:
        d = DFORM_RE.match(t)
        if d:
            disp = int(d.group(2))
            reg = d.group(3)
            if reg != "r1" and 10000 <= disp <= 26000:
                dev_offsets.add(disp)
            elif reg == "r1" and 56 <= disp <= 200 and d.group(1).startswith("l"):
                stack_reads.add(disp)

    for line in raw_lines:
        st = line.strip()
        if st.startswith("//"):
            continue
        lhs_eq = line.find("=")
        for m in re.finditer(r"\bctx\.(r([3-9]|10)|f([1-4]))\b", line):
            full = m.group(1)
            if re.match(r"^(?:ctx\.\w+\.\w+\s*=)", st) and lhs_eq != -1 and m.start() < lhs_eq:
                if full.startswith("r"):
                    written_r.add(full)
                else:
                    written_f.add(full)
            else:
                if full.startswith("r") and full not in written_r:
                    arg_r.add(full)
                elif full.startswith("f") and full not in written_f:
                    arg_f.add(full)
        if re.search(r"(?:__imp__|sub_[0-9A-Fa-f]{8}|REX_CALL|\bgoto\b|\bif\s*\()", st):
            break

    args_str = ",".join(sorted(arg_r, key=lambda s: int(s[1:])) + sorted(arg_f, key=lambda s: int(s[1:])))
    if stack_reads:
        args_str += " +stk[" + ",".join(str(x) for x in sorted(stack_reads)) + "]"
    offs_str = ",".join(f"{o}(0x{o:X})" for o in sorted(dev_offsets)[:16])
    return args_str or "-", offs_str or "-"


def find_table_candidates(tew_data, ref_defaults, label):
    """Scan tew_data at 4-byte alignment for (get, set, default) stride-12 tables matching ref_defaults."""
    n = len(ref_defaults)
    # Require contiguous match of at least min(n, 20) defaults where get/set look like 0 or .text code pointers
    hits = []
    # Fast anchor on a distinctive 4-default subsequence or start from index 10 for RS
    start_idx = 10 if n == 101 else 0
    sub_len = min(16, n - start_idx)
    anchor_pat = b"".join(struct.pack(">I", d) + b"...." * 2 for d in ref_defaults[start_idx:start_idx + sub_len])
    # Better: pack 4-word pattern? Let's search by default[start_idx] value (packed BE)
    needle = struct.pack(">I", ref_defaults[start_idx])
    pos = 0
    while True:
        idx = tew_data.find(needle, pos)
        if idx == -1:
            break
        pos = idx + 4
        if idx % 4 != 0:
            continue
        tbl_start = idx - (start_idx * 12 + 8)
        if tbl_start < 0 or tbl_start + n * 12 > len(tew_data):
            continue
        matches = 0
        valid_ptrs = 0
        for i in range(n):
            g, s, d = struct.unpack_from(">III", tew_data, tbl_start + i * 12)
            if d == ref_defaults[i]:
                matches += 1
            g_ok = (g == 0 or (CODE_LO <= g < CODE_HI and g % 4 == 0))
            s_ok = (s == 0 or (CODE_LO <= s < CODE_HI and s % 4 == 0))
            if g_ok and s_ok:
                valid_ptrs += 1
        if valid_ptrs == n and matches >= int(n * 0.7):
            hits.append((matches, BASE + tbl_start))
    hits.sort(reverse=True)
    return hits


def main():
    lines = []
    def log(s=""):
        lines.append(s)

    if not os.path.isfile(WD_IMG) or not os.path.isdir(WD_GEN):
        sys.exit(f"Watch Dogs reference not found at {WD_ROOT}")

    tew_data = open(TEW_IMG, "rb").read()
    wd_data = open(WD_IMG, "rb").read()

    # 1. Locate RenderState (101) & SamplerState (20) tables & kFormatTable
    log("====================================================================")
    log("1. RENDER STATE (101), SAMPLER STATE (20), AND FORMAT TABLE SCAN")
    log("====================================================================")
    WD_RS, WD_SS, WD_FMT = 0x83FF0930, 0x83FF0DF0, 0x8200C7D0
    wd_rs = [struct.unpack_from(">III", wd_data, WD_RS - BASE + 12 * i) for i in range(101)]
    wd_ss = [struct.unpack_from(">III", wd_data, WD_SS - BASE + 12 * i) for i in range(20)]
    rs_hits = find_table_candidates(tew_data, [x[2] for x in wd_rs], "RS")
    ss_hits = find_table_candidates(tew_data, [x[2] for x in wd_ss], "SS")
    log(f"TEW RenderState table hits: {[f'0x{a:08X} ({m}/101)' for m, a in rs_hits[:5]]}")
    log(f"TEW SamplerState table hits: {[f'0x{a:08X} ({m}/20)' for m, a in ss_hits[:5]]}")

    fmt_needle = wd_data[WD_FMT - BASE:WD_FMT - BASE + 64]
    fmt_off = tew_data.find(fmt_needle)
    log(f"TEW kFormatTable match (64 B of WD 0x{WD_FMT:08X}): " +
        (f"0x{BASE + fmt_off:08X}" if fmt_off != -1 else "NOT EXACT (checking 32 B prefix: " +
         (f"0x{BASE + tew_data.find(fmt_needle[:32]):08X})" if tew_data.find(fmt_needle[:32]) != -1 else "NONE)")))

    rs_code_addrs = set()
    if rs_hits:
        tew_rs_addr = rs_hits[0][1]
        log(f"\n--- TEW RenderState[10..100] at 0x{tew_rs_addr:08X} (vs WD defaults) ---")
        for i in range(10, 101):
            g, s, d = struct.unpack_from(">III", tew_data, tew_rs_addr - BASE + 12 * i)
            if s:
                rs_code_addrs.add(s)
            if g:
                rs_code_addrs.add(g)
            diff_note = f"  [DEF DIFF wd=0x{wd_rs[i][2]:08X}]" if d != wd_rs[i][2] else ""
            log(f"  RS[{i:3d}] set=0x{s:08X} get=0x{g:08X} def=0x{d:08X}{diff_note}")
    if ss_hits:
        tew_ss_addr = ss_hits[0][1]
        log(f"\n--- TEW SamplerState[0..19] at 0x{tew_ss_addr:08X} (vs WD defaults) ---")
        for i in range(20):
            g, s, d = struct.unpack_from(">III", tew_data, tew_ss_addr - BASE + 12 * i)
            if s:
                rs_code_addrs.add(s)
            if g:
                rs_code_addrs.add(g)
            diff_note = f"  [DEF DIFF wd=0x{wd_ss[i][2]:08X}]" if d != wd_ss[i][2] else ""
            log(f"  SS[{i:2d}] set=0x{s:08X} get=0x{g:08X} def=0x{d:08X}{diff_note}")

    # 2. Discover TEW's D3D9LTCG code range
    log("\n====================================================================")
    log("2. DISCOVERING THE EVIL WITHIN D3D9LTCG CODE RANGE")
    log("====================================================================")
    tew_funcs = load_funcs(TEW_GEN)
    vd_callers = []
    for fn, (feat, _ins, calls, _raw) in tew_funcs.items():
        vd_imps = [c for c in calls if "__imp__Vd" in c]
        if vd_imps:
            vd_callers.append((int(fn[4:], 16), fn, sorted(set(vd_imps))))
    vd_callers.sort()
    log(f"TEW total generated functions: {len(tew_funcs)}; Vd* callers: {len(vd_callers)}")
    for addr, fn, imps in vd_callers:
        log(f"  {fn}: {', '.join(imps)}")

    anchor_addrs = [a for a, _, _ in vd_callers] + list(rs_code_addrs)
    if anchor_addrs:
        anchor_addrs.sort()
        # Use 5th..95th percentile if outliers exist, then pad +-0x50000
        core_lo = anchor_addrs[0] - 0x40000
        core_hi = anchor_addrs[-1] + 0x40000
        d3d_cands = {k: v for k, v in tew_funcs.items() if core_lo <= int(k[4:], 16) <= core_hi}
        log(f"Anchor span: 0x{anchor_addrs[0]:08X}..0x{anchor_addrs[-1]:08X} -> D3D9LTCG window 0x{core_lo:08X}..0x{core_hi:08X} ({len(d3d_cands)} funcs)")
    else:
        core_lo, core_hi = CODE_LO, CODE_HI
        d3d_cands = tew_funcs
        log("WARNING: no Vd*/RS anchors; searching entire .text")

    # 3. Match Watch Dogs hooks -> TEW
    wd_hooks = parse_wd_hooks()
    wd_subs = {h[2] for h in wd_hooks}
    wd_funcs = load_funcs(WD_GEN, wd_subs)

    tew_hist = {k: collections.Counter(t[0] if t[0] not in (19, 31, 59, 63) else (t[0], t[1]) for t in []) for k in []}
    log("\n====================================================================")
    log(f"3. WATCH DOGS (XDK 21256) HOOKS -> TEW MATCHES ({len(wd_hooks)} hooks)")
    log("====================================================================")
    buckets = {"ge85": 0, "mid": 0, "low": 0, "missing": 0}
    arg_mismatches = []
    hook_results = []

    for src, kind, sub, label in wd_hooks:
        if sub not in wd_funcs:
            buckets["missing"] += 1
            log(f"[{src:12s}|{kind:10s}] {label:42s} wd={sub} -> NOT IN WD GEN")
            continue
        wfeat, wins, _wcalls, wraw = wd_funcs[sub]
        wd_args, wd_offs = analyze_arg_regs(wins, wraw)
        scored = sorted(((jaccard(wfeat, v[0]), k) for k, v in d3d_cands.items()), reverse=True)[:3]
        used_global = False
        if not scored or scored[0][0] < 0.65:
            gscored = sorted(((jaccard(wfeat, v[0]), k) for k, v in tew_funcs.items()), reverse=True)[:3]
            if gscored and (not scored or gscored[0][0] > scored[0][0]):
                scored = gscored
                used_global = True
        top_score, top_k = scored[0]
        second_score = scored[1][0] if len(scored) > 1 else 0.0
        tew_args, tew_offs = analyze_arg_regs(tew_funcs[top_k][1], tew_funcs[top_k][3])

        if top_score >= 0.85:
            buckets["ge85"] += 1
        elif top_score >= 0.65:
            buckets["mid"] += 1
        else:
            buckets["low"] += 1

        # Compare core register args (ignore stack reads if identical regs, strip +stk[...])
        w_core = wd_args.split(" +stk")[0]
        t_core = tew_args.split(" +stk")[0]
        arg_flag = ""
        if w_core != t_core and kind not in ("RS", "SS"):
            arg_flag = f" [ARG-DIFF wd={wd_args} vs tew={tew_args}]"
            arg_mismatches.append((src, label, sub, top_k, top_score, wd_args, tew_args))

        scope = "GLOBAL" if used_global else "D3D"
        mstr = "  ".join(f"{k}={s:.2f}(n={tew_funcs[k][0][3]})" for s, k in scored[:2])
        row = f"[{src:12s}|{kind:10s}|{scope:6s}] {label:42s} wd={sub}(n={wfeat[3]:3d}) -> {mstr} | args:[{tew_args}] | offs:[{tew_offs}]{arg_flag}"
        hook_results.append((kind, row))
        if kind not in ("RS", "SS"):
            log(row)

    # Also log RS/SS Jaccard summary only for non-obvious/diff/low-score cases
    rs_ss_rows = [r for k, r in hook_results if k in ("RS", "SS")]
    log(f"\n--- RS/SS hook Jaccard audit ({len(rs_ss_rows)} setters) ---")
    for r in rs_ss_rows:
        log(r)

    # 4. Structural CDevice & D3D9LTCG offset audit inside TEW D3D range
    log("\n====================================================================")
    log("4. TEW CDEVICE OFFSET AUDIT IN D3D9LTCG RANGE")
    log("====================================================================")
    interesting_offs = {
        "CreateDevice_alloc_0x6080": ("24704",),
        "BehaviorFlags_24392": ("24392",),
        "ThreadId_11016": ("11016",),
        "IsTitleProc_11020": ("11020",),
        "FenceTag_11036": ("11036",),
        "SwapFenceTag_11056": ("11056",),
        "SwapFlags_11069": ("11069",),
        "VDecl_12240": ("12240",),
        "Indices_12812": ("12812",),
        "RenderTarget_12816": ("12816",),
        "DepthStencil_12832": ("12832",),
        "StreamSrc_12836": ("12836",),
        "StreamStrides_12904": ("12904",),
        "Textures_12920": ("12920",),
        "Viewport_13024": ("13024",),
        "Scissor_13052": ("13052",),
        "PS_13068": ("13068",),
        "VS_13072": ("13072",),
        "Predication_13084": ("13084",),
        "Tiling_13124_13128": ("13124", "13128"),
        "VerticesRingEnd_13844": ("13844",),
        "CmdBuf_13920": ("13920",),
        "AutoSurf_15228_15236": ("15228", "15232", "15236"),
        "PresentFenceTag_15344": ("15344",),
        "SwapCount_16968": ("16968",),
        "FenceNoWrite_21940": ("21940",),
    }
    for label, pats in interesting_offs.items():
        hits = []
        for k in sorted(d3d_cands):
            txt_ins = "\n".join(d3d_cands[k][1])
            if any((f",{p}(" in txt_ins or f" {p}(" in txt_ins or f",{p}" in txt_ins) for p in pats):
                args_str, _offs_str = analyze_arg_regs(d3d_cands[k][1], d3d_cands[k][3])
                hits.append(f"{k}(n={d3d_cands[k][0][3]}, args={args_str})")
        log(f"  {label:26s}: {len(hits):2d} hits -> {', '.join(hits[:10])}")

    # 5. Summary of LTCG Arg-Register Mismatches
    log("\n====================================================================")
    log(f"5. LTCG ARGUMENT-REGISTER MISMATCHES ({len(arg_mismatches)})")
    log("====================================================================")
    for src, label, wsub, tsub, score, wargs, targs in arg_mismatches:
        log(f"  [{src:12s}] {label:40s} score={score:.2f} wd={wsub} args=[{wargs}] -> tew={tsub} args=[{targs}]")

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    print(f"Wrote {OUT_PATH} ({len(lines)} lines)")
    print(f"RS hits: {[hex(a) for _, a in rs_hits[:3]]}; SS hits: {[hex(a) for _, a in ss_hits[:3]]}")
    print(f"Vd* callers: {len(vd_callers)}; D3D9LTCG window funcs: {len(d3d_cands)}/{len(tew_funcs)}")
    print(f"Hook confidence: >=0.85: {buckets['ge85']}, 0.65..0.85: {buckets['mid']}, <0.65: {buckets['low']}, missing: {buckets['missing']}")
    print(f"LTCG arg-register diffs (non-RS/SS): {len(arg_mismatches)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
