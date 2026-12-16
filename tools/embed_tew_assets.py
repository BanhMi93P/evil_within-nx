#!/usr/bin/env python3
"""Stage TEW installer.png / startup.png into app/assets/ and embed them as C++ byte arrays."""
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PARENT = os.path.dirname(ROOT)

SRC_INSTALLER = os.path.join(PARENT, "installer.png")
SRC_STARTUP = os.path.join(PARENT, "startup.png")

ASSETS_DIR = os.path.join(ROOT, "app", "assets")
DST_INSTALLER = os.path.join(ASSETS_DIR, "installer.png")
DST_STARTUP = os.path.join(ASSETS_DIR, "startup.png")

OUT_H = os.path.join(ROOT, "app", "generated", "tew_embedded_assets.h")
OUT_CPP = os.path.join(ROOT, "app", "generated", "tew_embedded_assets.cpp")


def prepare_assets():
    if not os.path.isfile(SRC_INSTALLER):
        sys.exit(f"Missing required asset: {SRC_INSTALLER}")
    if not os.path.isfile(SRC_STARTUP):
        sys.exit(f"Missing required asset: {SRC_STARTUP}")

    os.makedirs(ASSETS_DIR, exist_ok=True)
    shutil.copyfile(SRC_INSTALLER, DST_INSTALLER)

    try:
        from PIL import Image

        with Image.open(SRC_STARTUP) as img:
            if img.mode not in ("RGB", "RGBA"):
                img = img.convert("RGBA")
            if img.size != (1280, 720):
                img = img.resize((1280, 720), Image.Resampling.LANCZOS)
            img.save(DST_STARTUP, format="PNG", optimize=True)
        print(f"Prepared 1280x720 optimized PNG: {DST_STARTUP} ({os.path.getsize(DST_STARTUP)} B)")
    except Exception as exc:
        print(f"Pillow unavailable or resize failed ({exc}); copying startup.png directly")
        shutil.copyfile(SRC_STARTUP, DST_STARTUP)


def main():
    prepare_assets()

    assets = [
        ("kTewInstallerPng", DST_INSTALLER),
        ("kTewStartupPng", DST_STARTUP),
    ]

    os.makedirs(os.path.dirname(OUT_H), exist_ok=True)
    with open(OUT_H, "w", encoding="utf-8", newline="\n") as hf:
        hf.write("#pragma once\n\n#include <cstddef>\n#include <cstdint>\n\nnamespace tew_assets {\n\n")
        for sym, _ in assets:
            hf.write(f"extern const uint8_t {sym}[];\n")
            hf.write(f"extern const size_t {sym}Size;\n")
        hf.write("\n}  // namespace tew_assets\n")

    with open(OUT_CPP, "w", encoding="utf-8", newline="\n") as cf:
        cf.write('#include "tew_embedded_assets.h"\n\nnamespace tew_assets {\n\n')
        for sym, path in assets:
            with open(path, "rb") as af:
                data = af.read()
            cf.write(f"const size_t {sym}Size = {len(data)};\n")
            cf.write(f"const uint8_t {sym}[{len(data)}] = {{\n")
            for off in range(0, len(data), 16):
                chunk = data[off : off + 16]
                cf.write("  " + ", ".join(f"0x{b:02X}" for b in chunk) + ",\n")
            cf.write("};\n\n")
        cf.write("}  // namespace tew_assets\n")

    print(
        f"Generated {OUT_H} and {OUT_CPP} "
        f"(installer={os.path.getsize(DST_INSTALLER)} B, startup={os.path.getsize(DST_STARTUP)} B)"
    )


if __name__ == "__main__":
    main()
