#!/usr/bin/env python3
"""ASTRAL AGE — entrypoint.

Copies keyframes.jpg (the sheet of 8 stills from video.mp4) to
/output/entry.png and prints that path. Standard library only.
"""
import os
import shutil
import sys


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    src = os.path.join(here, "keyframes.jpg")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    dst = os.path.join(out_dir, "entry.png")
    if not os.path.isfile(src):
        sys.exit(f"keyframes.jpg not found at {src}")
    shutil.copyfile(src, dst)
    print(dst)


if __name__ == "__main__":
    main()
