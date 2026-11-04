#!/usr/bin/env python3
"""Compare the hosted engine kit byte-for-byte with the canonical static export."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from drugtreasury.demo import build_demo

FILES = ("engine.json", "engine-manifest.json", "engine-worker.js")


def main():
    mismatches = []
    with TemporaryDirectory(prefix="drugtreasury-engine-kit-") as directory:
        generated = Path(directory)
        build_demo(generated)
        for name in FILES:
            hosted = ROOT / "hosted" / "public" / name
            if not hosted.is_file() or hosted.read_bytes() != (generated / name).read_bytes():
                mismatches.append(name)
    if mismatches:
        print("Hosted engine kit differs from the canonical Python export: " + ", ".join(mismatches), file=sys.stderr)
        print("Regenerate with `python -m drugtreasury build-demo <temporary-directory>` and review/copy the kit together.", file=sys.stderr)
        return 1
    print("Hosted engine kit matches the canonical Python export (3 files).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
