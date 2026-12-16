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


def build_specs_for_shader(prefix, glsl, defaults, logged_specs):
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
        for s in logged_specs:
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

    for s in logged_specs:
        specs.append(s)
        if 990 in default_ids and 990 not in s and 926 in s:
            s_990 = dict(s)
            s_990[990] = 3 if (out_count >= 2 or s.get(901) == 65280) else 1
            specs.append(s_990)
        if all_plain and 926 in s and pf_slots:
            s_ap = dict(s)
            s_ap[926] = all_plain
            specs.append(s_ap)

    return specs


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--glsl', default=os.path.join(ROOT, 'out', 'deko3d_shaders', 'glsl_opt'))
    ap.add_argument('--out', default=os.path.join(ROOT, 'out', 'deko3d_shaders', 'deko3d_shaders.bin'))
    ap.add_argument('--logged', default=os.path.join(TOOLS_DIR, 'tew_logged_variants.json'))
    ap.add_argument('--fresh', action='store_true', help='rebuild cache from scratch without reading existing .bin')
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

    seen_variants = set()
    todo = {}
    for name in files:
        prefix = name[:2]
        stage = 'vert' if prefix == 'vs' else 'frag'
        glsl = open(os.path.join(a.glsl, name), 'rb').read().decode('utf-8')
        defaults = dvc.spec_defaults(glsl)
        for spec in build_specs_for_shader(prefix, glsl, defaults, logged_map.get(name, [])):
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
