#!/usr/bin/env python3
"""Patch UTF-8 title and author strings into a Nintendo Switch .nacp file."""
import sys


def main() -> int:
    if len(sys.argv) != 3:
        sys.stderr.write("Usage: fix_nacp_utf8.py <nacp_path> <meta_utf8_txt>\n")
        return 2

    nacp_path, meta_path = sys.argv[1], sys.argv[2]
    with open(meta_path, "r", encoding="utf-8") as mf:
        lines = mf.read().splitlines()
    title = (lines[0] if len(lines) > 0 else "").encode("utf-8")[:0x1FF]
    author = (lines[1] if len(lines) > 1 else "").encode("utf-8")[:0xFF]

    with open(nacp_path, "rb") as nf:
        data = bytearray(nf.read())

    if len(data) < 0x300 * 16:
        sys.stderr.write(f"Unexpected NACP size {len(data)} in {nacp_path}\n")
        return 1

    title_padded = title.ljust(0x200, b"\x00")
    author_padded = author.ljust(0x100, b"\x00")
    for i in range(16):
        base = i * 0x300
        cur_title = data[base : base + 0x200].split(b"\x00", 1)[0]
        cur_author = data[base + 0x200 : base + 0x300].split(b"\x00", 1)[0]
        if cur_title or cur_author:
            data[base : base + 0x200] = title_padded
            data[base + 0x200 : base + 0x300] = author_padded

    with open(nacp_path, "wb") as nf:
        nf.write(data)
    return 0


if __name__ == "__main__":
    sys.exit(main())
