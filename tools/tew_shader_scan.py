#!/usr/bin/env python3
"""Offline Xbox 360 shader scanner and extractor for The Evil Within (Zwei.exe).

Extracts every vertex (.v360) and pixel (.p360) shader container across:
  - Base disc .tpr/.str archives (../game/base)
  - Title Update 5 .tpr archives (../dlc-update/update/patch)
  - All extracted DLC .tpr/.str archives (../dlc-update/dlc)
  - Embedded containers inside the TU5-patched image (out/renut_image.bin)

Writes deduplicated containers named {vs,ps}_<xxh3_64>.bin (matching Renut's
XXH3_64bits lookup key) into out/renut_shader_dump/.

  python tools/tew_shader_scan.py [--out out/renut_shader_dump] [--include-str]
"""
import argparse
import os
import struct
import sys
import zlib

import xxhash

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS_DIR)
PARENT = os.path.dirname(ROOT)
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

from renut_shader_dump import find_shader_headers  # noqa: E402

TPR_MAGIC = 0x2294ABCD


def validate_shader_at(buf, offset):
    """Validate an Xbox 360 shader container at `offset` in `buf` and return (kind, blob) or None."""
    if offset + 0x24 > len(buf):
        return None
    magic = struct.unpack_from('>I', buf, offset)[0]
    if (magic & 0xFFFFFF00) != 0x102A1100:
        return None
    virt, phys = struct.unpack_from('>II', buf, offset + 4)
    ct, dt, so = struct.unpack_from('>III', buf, offset + 0x10)
    if not (0x24 <= virt < 0x10000 and 0 < phys < 0x100000 and offset + virt + phys <= len(buf)):
        return None
    if ct >= virt or dt >= virt or not (0x24 <= so < virt - 8):
        return None
    poff, psize = struct.unpack_from('>II', buf, offset + so)
    if poff + psize != phys:
        return None
    kind = 'vs' if (magic & 1) else 'ps'
    return kind, buf[offset:offset + virt + phys]


def parse_tpr_entries(path):
    """Yield (name, offset, comp_sz, uncomp_sz) for entries inside a 0x2294ABCD archive."""
    with open(path, 'rb') as f:
        hdr = f.read(12)
        if len(hdr) < 12:
            return
        magic, toff, tsz = struct.unpack('>III', hdr)
        if magic != TPR_MAGIC:
            return
        f.seek(toff)
        table = f.read(tsz)
    if len(table) < 28:
        raise ValueError(f'truncated table ({len(table)} B) in {path}')
    num_files, _b, _c, d, e = struct.unpack_from('>IIIII', table, 0)
    pos = 20 + (d + e) * 2
    str_sz, str_cnt = struct.unpack_from('>II', table, pos)
    pos += 8
    str_blob = table[pos:pos + str_sz]
    pos += str_sz
    strings = str_blob.split(b'\x00')
    if strings and strings[-1] == b'':
        strings = strings[:-1]
    if len(strings) != str_cnt:
        raise ValueError(f'string count mismatch ({len(strings)} != {str_cnt}) in {path}')
    if pos + num_files * 16 > len(table):
        raise ValueError(f'entry table past end ({pos + num_files * 16} > {len(table)}) in {path}')
    for idx in range(num_files):
        str_idx, offset, comp_sz, uncomp_sz = struct.unpack_from('>IIII', table, pos + idx * 16)
        name = strings[str_idx].decode('ascii', 'replace')
        yield name, offset, comp_sz, uncomp_sz


def extract_shader_entry(f, name, offset, comp_sz, uncomp_sz):
    """Read, decompress (if needed), unwrap 8-byte (hash, size) prefix, and return (kind, blob, was_comp)."""
    is_comp = comp_sz != uncomp_sz and comp_sz > 0
    read_sz = comp_sz if is_comp else uncomp_sz
    f.seek(offset)
    raw = f.read(read_sz)
    if len(raw) != read_sz:
        raise ValueError(f'short read for {name}: got {len(raw)} of {read_sz}')
    if is_comp:
        data = zlib.decompressobj(-15).decompress(raw)
        if len(data) != uncomp_sz:
            raise ValueError(f'decompressed size mismatch for {name}: got {len(data)} != {uncomp_sz}')
    else:
        data = raw

    # Resource entries (.p360/.v360) store an 8-byte (hash, container_size) prefix before 0x102A11xx.
    res = validate_shader_at(data, 8)
    if res is None:
        res = validate_shader_at(data, 0)
    else:
        _, container_sz = struct.unpack_from('>II', data, 0)
        if container_sz != len(res[1]):
            raise ValueError(f'prefix container_sz mismatch for {name}: {container_sz} != {len(res[1])}')
    if res is None:
        raise ValueError(f'invalid Xbox 360 shader header in {name} (len={len(data)})')
    kind, blob = res
    expected_kind = 'vs' if name.lower().endswith('.v360') else 'ps'
    if kind != expected_kind:
        raise ValueError(f'extension/magic mismatch for {name}: {kind} vs {expected_kind}')
    return kind, blob, is_comp


def scan_archive(path, seen_hashes, out_dir, stats):
    """Scan one .tpr or .str archive for .p360/.v360 entries."""
    with open(path, 'rb') as f:
        head = f.read(4)
        if len(head) < 4 or struct.unpack('>I', head)[0] != TPR_MAGIC:
            return False
    stats['archives'] += 1
    with open(path, 'rb') as f:
        for name, offset, comp_sz, uncomp_sz in parse_tpr_entries(path):
            low = name.lower()
            if not (low.endswith('.p360') or low.endswith('.v360')):
                continue
            try:
                kind, blob, is_comp = extract_shader_entry(f, name, offset, comp_sz, uncomp_sz)
            except Exception as exc:
                stats['chunks_fail'] += 1
                print(f'FAIL: {path} :: {name}: {exc}', file=sys.stderr)
                continue
            stats['chunks_ok'] += 1
            if is_comp:
                stats['comp'] += 1
            else:
                stats['uncomp'] += 1
            digest = xxhash.xxh3_64_hexdigest(blob)
            key = f'{kind}_{digest}'
            if key not in seen_hashes:
                seen_hashes.add(key)
                stats['unique_' + kind] += 1
                out_path = os.path.join(out_dir, f'{key}.bin')
                if not os.path.exists(out_path):
                    with open(out_path, 'wb') as out_f:
                        out_f.write(blob)
    return True


def collect_archives(root_dir, include_str):
    if not os.path.isdir(root_dir):
        return []
    exts = ('.tpr', '.str') if include_str else ('.tpr',)
    found = []
    for dirpath, _dirnames, filenames in os.walk(root_dir):
        for fn in sorted(filenames):
            if fn.lower().endswith(exts):
                found.append(os.path.join(dirpath, fn))
    return sorted(found)


def scan_group(label, root_dir, include_str, seen_hashes, out_dir):
    stats = {
        'label': label,
        'archives': 0,
        'uncomp': 0,
        'comp': 0,
        'chunks_ok': 0,
        'chunks_fail': 0,
        'unique_vs': 0,
        'unique_ps': 0,
    }
    for arc in collect_archives(root_dir, include_str):
        scan_archive(arc, seen_hashes, out_dir, stats)
    return stats


def scan_image(image_path, seen_hashes, out_dir):
    stats = {
        'label': 'XEX image',
        'archives': 1 if os.path.isfile(image_path) else 0,
        'uncomp': 0,
        'comp': 0,
        'chunks_ok': 0,
        'chunks_fail': 0,
        'unique_vs': 0,
        'unique_ps': 0,
    }
    if not os.path.isfile(image_path):
        return stats
    data = open(image_path, 'rb').read()
    for off in find_shader_headers(data, aligned=True):
        res = validate_shader_at(data, off)
        if res is None:
            stats['chunks_fail'] += 1
            continue
        kind, blob = res
        stats['chunks_ok'] += 1
        stats['uncomp'] += 1
        digest = xxhash.xxh3_64_hexdigest(blob)
        key = f'{kind}_{digest}'
        if key not in seen_hashes:
            seen_hashes.add(key)
            stats['unique_' + kind] += 1
            out_path = os.path.join(out_dir, f'{key}.bin')
            if not os.path.exists(out_path):
                with open(out_path, 'wb') as out_f:
                    out_f.write(blob)
    return stats


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--base', default=os.path.join(PARENT, 'game', 'base'))
    ap.add_argument('--update', default=os.path.join(PARENT, 'dlc-update', 'update', 'patch'))
    ap.add_argument('--dlc', default=os.path.join(PARENT, 'dlc-update', 'dlc'))
    ap.add_argument('--image', default=os.path.join(ROOT, 'out', 'renut_image.bin'))
    ap.add_argument('--out', default=os.path.join(ROOT, 'out', 'renut_shader_dump'))
    ap.add_argument('--include-str', action='store_true', default=True,
                    help='also inspect .str archives for 0x2294ABCD tables (default: on)')
    a = ap.parse_args()

    os.makedirs(a.out, exist_ok=True)
    seen_hashes = set()
    groups = [
        ('Base ISO', a.base),
        ('TU5 Patch', a.update),
    ]
    if os.path.isdir(a.dlc):
        for entry in sorted(os.listdir(a.dlc)):
            sub = os.path.join(a.dlc, entry)
            if os.path.isdir(sub):
                groups.append((f'DLC {entry[:8]}', sub))

    all_stats = []
    for label, path in groups:
        all_stats.append(scan_group(label, path, a.include_str, seen_hashes, a.out))
    all_stats.append(scan_image(a.image, seen_hashes, a.out))

    tot_ok = sum(s['chunks_ok'] for s in all_stats)
    tot_fail = sum(s['chunks_fail'] for s in all_stats)
    tot_comp = sum(s['comp'] for s in all_stats)
    tot_uncomp = sum(s['uncomp'] for s in all_stats)
    tot_vs = sum(s['unique_vs'] for s in all_stats)
    tot_ps = sum(s['unique_ps'] for s in all_stats)

    print(f'{"Source":<16} {"Arcs":>5} {"Uncomp":>7} {"Comp":>6} {"OK":>7} {"Fail":>5} {"+VS":>6} {"+PS":>6}')
    print('-' * 67)
    for s in all_stats:
        print(f'{s["label"]:<16} {s["archives"]:>5} {s["uncomp"]:>7} {s["comp"]:>6} '
              f'{s["chunks_ok"]:>7} {s["chunks_fail"]:>5} {s["unique_vs"]:>6} {s["unique_ps"]:>6}')
    print('-' * 67)
    print(f'{"TOTAL":<16} {sum(s["archives"] for s in all_stats):>5} {tot_uncomp:>7} {tot_comp:>6} '
          f'{tot_ok:>7} {tot_fail:>5} {tot_vs:>6} {tot_ps:>6}')
    print(f'\nUnique shaders written/verified in {a.out}: {tot_vs} VS + {tot_ps} PS = {tot_vs + tot_ps} total')
    return 1 if tot_fail > 0 else 0


if __name__ == '__main__':
    sys.exit(main())
