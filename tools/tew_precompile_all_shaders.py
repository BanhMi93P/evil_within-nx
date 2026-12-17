#!/usr/bin/env python3
"""Offline Switch DKSH pre-compiler for all 610 The Evil Within shaders.

Merges all offline generic, Switch prebuild (932=5 VS, 977=1 PS), early-Z,
clip/tessellation, and common alpha-test specialization variants across every
shader in out/deko3d_shaders/glsl_opt/ into deko3d_shaders.bin without needing
gameplay logs. Reuses deko3d_variant_cache.py helpers and preserves existing entries.
"""
import argparse
import concurrent.futures
import json
import os
import re
import struct
import sys

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS_DIR)
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

import deko3d_variant_cache as dvc  # noqa: E402


def _core_non_onex_specs(glsl, default_ids, out_count, all_plain, pf_conv_defaults):
    non_onex = all_plain & 0x7FFFFFFF
    if not non_onex or non_onex == all_plain:
        return []
    core = [
        {926: non_onex},
        {903: 8, 926: non_onex},
        {903: 8, 909: 1, 926: non_onex},
        {901: 65520, 903: 8, 909: 1, 926: non_onex},
        {901: 61440, 903: 8, 909: 1, 926: non_onex},
    ]
    if 'dFdxCoarse' in glsl or 'out_var_SV_Target1' in glsl or out_count == 1:
        core.extend([
            {901: 65520, 903: 8, 926: non_onex},
            {901: 61440, 903: 8, 926: non_onex},
            {901: 65280, 903: 8, 909: 1, 926: non_onex},
        ])
    out = list(core)
    if pf_conv_defaults:
        for ps_sp in core:
            out.append({**ps_sp, **pf_conv_defaults})
    return out


def _unique(seq):
    out = []
    for x in seq:
        if x not in out:
            out.append(x)
    return out


def load_pc_list(pc_list_path, glsl_cache):
    """Collect observed (VS, 905) and (PS, 906) masks from a PC RNPL pipeline list."""
    pc_vs_905, pc_ps_906 = {}, {}
    if not pc_list_path or not os.path.isfile(pc_list_path):
        return pc_vs_905, pc_ps_906
    data = open(pc_list_path, 'rb').read()
    if len(data) < 16 or data[:4] != b'RNPL':
        return pc_vs_905, pc_ps_906
    by_hash = {(f[:2], int(f[3:19], 16)): (f, txt) for f, txt in glsl_cache.items()}
    at = 16
    while at + 4 <= len(data):
        sz = struct.unpack_from('<I', data, at)[0]
        if at + 4 + sz > len(data):
            break
        vh, ph = struct.unpack_from('<QQ', data, at + 4)
        vt = by_hash.get(('vs', vh))
        pt = by_hash.get(('ps', ph))
        if vt:
            vname, vtxt = vt
            out_m = dvc.location_mask(vtxt, dvc.LOC_OUT_RE)
            in_m = dvc.location_mask(pt[1], dvc.LOC_IN_RE) if pt else 0
            pc_vs_905.setdefault(vname, set()).add(out_m & in_m)
            if pt:
                pname, _ = pt
                m906 = in_m & dvc.vs_zero_mask(vtxt)
                if m906:
                    pc_ps_906.setdefault(pname, set()).add(m906)
        at += 4 + sz
    return pc_vs_905, pc_ps_906


def build_specs_for_shader(prefix, glsl, defaults, logged_specs, pc_masks=None):
    """Return list of specialization constant dicts for one VS or PS."""
    default_ids = {cid for cid, _ in defaults}
    if prefix == 'vs':
        specs = [
            {},
            {905: 0, 929: 0},
            {905: 1, 929: 0},
            {905: 1, 929: 0, 932: 5},
            {905: 0, 929: 0, 932: 5},
            {932: 5},
            {929: 0, 932: 5},
            {904: 1, 929: 0, 932: 5},
        ]
        if 1001 in default_ids:
            specs.append({904: 1, 929: 0, 932: 5, 1001: 0})
            specs.append({904: 1, 929: 0, 932: 5, 1001: 1})
        seeds = list(logged_specs)
        for m905 in sorted(pc_masks or ()):
            seeds.append({905: m905, 929: 0})
        c_932 = [None, 5] if 932 in default_ids else [None]
        c_1001 = [None, 0, 1] if 1001 in default_ids else [None]
        c_904 = [None, 1] if 904 in default_ids else [None]
        for sp in seeds:
            fetch_variants = [sp]
            if any(920 <= k <= 923 for k in sp):
                fetch_variants.append({k: v for k, v in sp.items() if not (920 <= k <= 923)})
            for fv in fetch_variants:
                for v932 in c_932:
                    for v1001 in c_1001:
                        for v904 in c_904:
                            s = dict(fv)
                            if v932 is None:
                                s.pop(932, None)
                            else:
                                s[932] = v932
                            if v1001 is None:
                                s.pop(1001, None)
                            else:
                                s[1001] = v1001
                            if v904 is None:
                                s.pop(904, None)
                            else:
                                s[904] = v904
                            if 929 in default_ids:
                                s[929] = 0
                            specs.append(s)
        return specs

    specs = [
        {},
        {977: 1},
        {909: 1, 977: 1},
        {901: 65520},
        {901: 65520, 909: 1},
        {901: 65520, 903: 8, 909: 1},
        {901: 65280},
        {901: 65280, 909: 1},
        {901: 61440},
        {901: 61440, 909: 1},
        {901: 61455},
        {901: 61448},
        {901: 65535},
        {901: 65534, 909: 1},
        {901: 61644, 909: 1},
        {901: 65484, 909: 1},
    ]
    for a in (5, 7, 8):
        specs.append({903: a, 977: 1})
        specs.append({903: a, 909: 1, 977: 1})

    pf_slots = sorted({int(x) for x in re.findall(r'\bg_sasrtPlainFetch >> (\d+)u', glsl)})
    onex_only = (1 << 31) if 926 in default_ids else 0
    all_plain = ((1 << 31) | sum(1 << r for r in pf_slots)) if (926 in default_ids and pf_slots) else onex_only
    out_count = len(re.findall(r'layout\(location = \d\) out vec4 out_var_SV_Target\d+\s*;', glsl))

    if 990 in default_ids:
        specs.extend([
            {990: 1},
            {909: 1, 990: 1},
            {901: 65520, 990: 1},
            {901: 65520, 909: 1, 990: 1},
            {901: 65280, 990: 1},
            {901: 65280, 909: 1, 990: 1},
            {901: 61440, 990: 1},
            {901: 61440, 909: 1, 990: 1},
            {990: 3},
            {909: 1, 990: 3},
            {901: 65280, 990: 3},
            {901: 65280, 909: 1, 990: 3},
            {901: 61440, 990: 3},
            {901: 61440, 909: 1, 990: 3},
        ])

    conv_defaults = {}
    for r in range(8):
        if 950 + r in default_ids:
            conv_defaults[950 + r] = 32768
        if 958 + r in default_ids:
            conv_defaults[958 + r] = 128
        if 966 + r in default_ids:
            conv_defaults[966 + r] = 128

    pf_conv_defaults = {950 + r: 32768 for r in pf_slots if r < 8 and (950 + r) in default_ids}
    for r in range(8):
        if (958 + r) in default_ids:
            pf_conv_defaults[958 + r] = 128
        if (966 + r) in default_ids:
            pf_conv_defaults[966 + r] = 128

    if all_plain:
        plain_specs = [
            {926: all_plain},
            {903: 8, 926: all_plain},
            {903: 8, 926: all_plain, 977: 1},
            {903: 8, 909: 1, 926: all_plain},
            {903: 8, 909: 1, 926: all_plain, 977: 1},
            {901: 65520, 903: 8, 926: all_plain, 977: 1},
            {901: 65520, 903: 8, 909: 1, 926: all_plain},
            {901: 65520, 903: 8, 909: 1, 926: all_plain, 977: 1},
            {901: 65280, 903: 8, 909: 1, 926: all_plain},
            {901: 65280, 903: 8, 909: 1, 926: all_plain, 977: 1},
            {901: 61440, 903: 8, 909: 1, 926: all_plain},
            {901: 61440, 903: 8, 909: 1, 926: all_plain, 977: 1},
            {901: 61440, 903: 8, 926: all_plain, 977: 1},
            {901: 61448, 903: 8, 926: all_plain},
            {901: 61448, 903: 8, 926: all_plain, 977: 1},
            {901: 61455, 903: 8, 926: all_plain},
            {901: 61455, 903: 8, 926: all_plain, 977: 1},
        ]
        if 990 in default_ids:
            plain_specs.extend([
                {926: all_plain, 990: 1},
                {901: 65520, 903: 8, 926: all_plain, 977: 1, 990: 1},
                {901: 65520, 903: 8, 909: 1, 926: all_plain, 990: 1},
                {901: 65520, 903: 8, 909: 1, 926: all_plain, 977: 1, 990: 1},
                {901: 65280, 903: 8, 909: 1, 926: all_plain, 990: 1},
                {901: 65280, 903: 8, 909: 1, 926: all_plain, 977: 1, 990: 1},
                {901: 61440, 903: 8, 909: 1, 926: all_plain, 990: 1},
                {901: 61440, 903: 8, 909: 1, 926: all_plain, 977: 1, 990: 1},
                {901: 61440, 903: 8, 926: all_plain, 977: 1, 990: 1},
                {901: 61448, 903: 8, 926: all_plain, 990: 1},
                {901: 61455, 903: 8, 926: all_plain, 990: 1},
            ])
        if 990 in default_ids and out_count >= 2:
            plain_specs.extend([
                {926: all_plain, 990: 3},
                {901: 65280, 909: 1, 990: 3},
                {901: 65280, 903: 8, 909: 1, 926: all_plain, 990: 3},
                {901: 65280, 903: 8, 909: 1, 926: all_plain, 977: 1, 990: 3},
            ])
        if onex_only and onex_only != all_plain:
            plain_specs.extend([
                {926: onex_only},
                {903: 8, 909: 1, 926: onex_only, 977: 1},
            ])
            if 990 in default_ids:
                plain_specs.extend([
                    {926: onex_only, 990: 1},
                    {901: 65520, 903: 8, 909: 1, 926: onex_only, 990: 1},
                ])
        specs.extend(plain_specs)
        for conv_map in (conv_defaults, pf_conv_defaults):
            if conv_map:
                for ps_sp in plain_specs:
                    if 926 in ps_sp:
                        specs.append({**ps_sp, **conv_map})
        # Precompile core non-1x (bit 31 cleared on 926 -> g_sasrtOneX = false) variants for 540p/600p
        # so generic() fallback and common alpha/early-Z/VT passes hit cache without runtime uam stalls.
        specs.extend(_core_non_onex_specs(glsl, default_ids, out_count, all_plain, pf_conv_defaults))

    seeds = list(logged_specs)
    for m906 in sorted(pc_masks or ()):
        seeds.append({906: m906})
        seeds.append({901: 65520, 906: m906, 909: 1})

    c_977 = [None, 1] if 977 in default_ids else [None]
    for sp in seeds:
        gen = {k: v for k, v in sp.items() if k not in (903, 926, 977) and not (950 <= k <= 973)}
        specs.append(gen)
        raw_990 = [sp.get(990)]
        if 990 in default_ids:
            raw_990.extend([None, 1])
            if out_count >= 2:
                raw_990.append(3)
        c_990 = _unique(raw_990)
        raw_926 = [None]
        if all_plain:
            raw_926.extend([all_plain, all_plain & 0x7FFFFFFF])
        if 926 in sp:
            raw_926.extend([sp[926], sp[926] & 0x7FFFFFFF])
        c_926 = _unique(raw_926)
        for v990 in c_990:
            for v977 in c_977:
                for v926 in c_926:
                    convs = ({}, pf_conv_defaults, conv_defaults) if v926 is not None else ({},)
                    for conv in convs:
                        s = dict(gen)
                        if v990 is not None:
                            s[990] = v990
                        else:
                            s.pop(990, None)
                        if v977 is not None:
                            s[977] = v977
                        if v926 is not None:
                            s[903] = 8
                            s[926] = v926
                            s.update(conv)
                        specs.append(s)

    return specs


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--glsl', default=os.path.join(ROOT, 'out', 'deko3d_shaders', 'glsl_opt'))
    ap.add_argument('--out', default=os.path.join(ROOT, 'out', 'deko3d_shaders', 'deko3d_shaders.bin'))
    ap.add_argument('--logged', default=os.path.join(TOOLS_DIR, 'tew_logged_variants.json'))
    ap.add_argument('--pc-list', default=os.path.join(os.path.dirname(ROOT), 'temp', 'build_pc', 'pipeline_list.bin'))
    ap.add_argument('--fresh', action='store_true', help='rebuild cache from scratch without reading existing .bin')
    ap.add_argument('--non-onex-only', action='store_true',
                    help='only hash and compile missing core non-1x PS variants into existing .bin')
    ap.add_argument('--jobs', type=int, default=max(1, (os.cpu_count() or 4) - 2))
    a = ap.parse_args()

    entries = {} if a.fresh else dvc.read_cache(a.out)
    existing_count = len(entries)

    logged_map = {}
    if a.logged and os.path.isfile(a.logged):
        raw_logged = json.load(open(a.logged, 'r', encoding='utf-8'))
        for name, spec_list in raw_logged.items():
            logged_map[name] = [{int(k): int(v) for k, v in sp.items()} for sp in spec_list]
        print(f'tew_precompile_all_shaders: loaded {sum(len(v) for v in logged_map.values())} logged specs '
              f'across {len(logged_map)} shaders from {a.logged}')

    files = sorted(f for f in os.listdir(a.glsl) if re.fullmatch(r'(vs|ps)_[0-9A-F]{16}\.glsl', f))
    if not files:
        sys.exit(f'tew_precompile_all_shaders: no glsl files in {a.glsl}')

    glsl_cache = {name: open(os.path.join(a.glsl, name), 'rb').read().decode('utf-8') for name in files}
    pc_vs_905, pc_ps_906 = ({}, {}) if a.non_onex_only else load_pc_list(a.pc_list, glsl_cache)
    if pc_vs_905 or pc_ps_906:
        print(f'tew_precompile_all_shaders: PC pipeline list yielded {sum(len(v) for v in pc_vs_905.values())} '
              f'(VS,905) and {sum(len(v) for v in pc_ps_906.values())} (PS,906) masks from {a.pc_list}')

    seen_variants = set()
    todo = {}
    for name in files:
        prefix = name[:2]
        if a.non_onex_only and prefix != 'ps':
            continue
        stage = 'vert' if prefix == 'vs' else 'frag'
        glsl = glsl_cache[name]
        defaults = dvc.spec_defaults(glsl)
        if a.non_onex_only:
            default_ids = {cid for cid, _ in defaults}
            if 926 not in default_ids:
                continue
            pf_slots = sorted({int(x) for x in re.findall(r'\bg_sasrtPlainFetch >> (\d+)u', glsl)})
            all_plain = (1 << 31) | sum(1 << r for r in pf_slots)
            out_count = len(re.findall(r'layout\(location = \d\) out vec4 out_var_SV_Target\d+\s*;', glsl))
            pf_conv_defaults = {950 + r: 32768 for r in pf_slots if r < 8 and (950 + r) in default_ids}
            for r in range(8):
                if (958 + r) in default_ids:
                    pf_conv_defaults[958 + r] = 128
                if (966 + r) in default_ids:
                    pf_conv_defaults[966 + r] = 128
            spec_list = _core_non_onex_specs(glsl, default_ids, out_count, all_plain, pf_conv_defaults)
        else:
            pc_masks = pc_vs_905.get(name) if prefix == 'vs' else pc_ps_906.get(name)
            spec_list = build_specs_for_shader(prefix, glsl, defaults, logged_map.get(name, []), pc_masks)
        for spec in spec_list:
            defines = dvc.variant_defines(defaults, spec)
            if (name, defines) in seen_variants:
                continue
            seen_variants.add((name, defines))
            text = dvc.variant_text(glsl, defines).encode('utf-8')
            key = dvc.fnv1a64(text)
            if key not in entries and key not in todo:
                todo[key] = (key, stage, text)

    work = list(todo.values())
    print(f'tew_precompile_all_shaders: {len(files)} shaders, {len(seen_variants)} unique variants '
          f'({existing_count} already cached, {len(work)} to compile)')

    failed = 0
    if work:
        with concurrent.futures.ThreadPoolExecutor(a.jobs) as ex:
            for i, (key, dksh, err) in enumerate(ex.map(dvc.compile_one, work)):
                if dksh is None:
                    failed += 1
                    if failed <= 10:
                        print(f'  uam failed for {key:016X}: {err}', file=sys.stderr)
                else:
                    entries[key] = dksh
                if (i + 1) % 200 == 0:
                    print(f'  {i + 1}/{len(work)}', flush=True)

    if failed > 0:
        sys.exit(f'tew_precompile_all_shaders: {failed} variants failed uam compilation')

    out = bytearray(b'BDKC' + struct.pack('<I', 1) + dvc.TAG)
    for key in sorted(entries):
        out += struct.pack('<QI', key, len(entries[key])) + entries[key]
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    open(a.out + '.tmp', 'wb').write(out)
    os.replace(a.out + '.tmp', a.out)
    print(f'tew_precompile_all_shaders: {len(entries)} total variants, {len(out) >> 10} KB -> {a.out} (0 failed)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
