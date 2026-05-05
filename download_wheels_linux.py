#!/usr/bin/env python3
"""
Download WHL files compatible with Linux x86_64 and Python 3.12
based on libraries already present in this repository.

Usage:
    python download_wheels_linux.py [--source DIR] [--output DIR]

Scans every *.whl file in --source (and its immediate subdirectories),
extracts package name + version, then downloads the matching wheel for
  Python 3.12 / manylinux2014_x86_64 / cp312
into the mirrored directory structure under --output.

Pure-python (none-any) and abi3 wheels are already compatible, but are
re-downloaded anyway so the output folder is self-contained.
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path

TARGET_PYTHON = "3.12"
TARGET_ABI = "cp312"
# manylinux2014_x86_64 covers glibc 2.17+ and is accepted by pip for
# manylinux_2_17_x86_64 / manylinux_2_24_x86_64 / manylinux_2_28_x86_64 too.
PLATFORMS = [
    "manylinux2014_x86_64",
    "manylinux_2_17_x86_64",
    "linux_x86_64",
]


def parse_whl(filename: str) -> tuple[str, str]:
    """Return (normalised-name, version) from a wheel filename."""
    m = re.match(r"^([A-Za-z0-9][A-Za-z0-9_.-]*?)-([A-Za-z0-9_.!+]+)-", filename)
    if m:
        name = re.sub(r"[-_.]+", "-", m.group(1)).lower()
        return name, m.group(2)
    return "", ""


def pip_download(pkg_spec: str, dest: Path, platform: str) -> tuple[bool, str]:
    cmd = [
        sys.executable, "-m", "pip", "download",
        "--python-version", TARGET_PYTHON,
        "--platform", platform,
        "--abi", TARGET_ABI,
        "--only-binary=:all:",
        "--no-deps",
        "--dest", str(dest),
        pkg_spec,
    ]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode == 0, r.stderr


def download_one(name: str, version: str, dest: Path) -> tuple[bool, str]:
    """Try versioned spec then unversioned, across all platform tags."""
    specs = [f"{name}=={version}", name]
    for spec in specs:
        for platform in PLATFORMS:
            ok, err = pip_download(spec, dest, platform)
            if ok:
                label = spec if spec != name else f"{name} (latest)"
                return True, label
    return False, f"{name}=={version}"


def process_directory(src_dir: Path, dst_dir: Path) -> tuple[list, list]:
    dst_dir.mkdir(parents=True, exist_ok=True)

    # Collect unique packages (last version wins if duplicates)
    packages: dict[str, str] = {}
    for whl in sorted(src_dir.glob("*.whl")):
        name, version = parse_whl(whl.name)
        if name:
            packages[name] = version

    success, failed = [], []
    for name, version in sorted(packages.items()):
        print(f"  {name}=={version} ... ", end="", flush=True)
        ok, label = download_one(name, version, dst_dir)
        if ok:
            print(f"ok ({label})")
            success.append(label)
        else:
            print("FAILED")
            failed.append(f"{name}=={version}")

    return success, failed


def main():
    parser = argparse.ArgumentParser(
        description="Download Linux/cp312 wheels mirroring an existing wheel directory."
    )
    parser.add_argument(
        "--source", default="libraries",
        help="Source directory with existing WHL files (default: libraries)",
    )
    parser.add_argument(
        "--output", default="libraries_linux_cp312",
        help="Output directory for downloaded wheels (default: libraries_linux_cp312)",
    )
    args = parser.parse_args()

    src = Path(args.source)
    dst = Path(args.output)

    if not src.exists():
        print(f"Error: source directory '{src}' does not exist", file=sys.stderr)
        sys.exit(1)

    print(f"Target: Python {TARGET_PYTHON} | ABI {TARGET_ABI} | platforms {PLATFORMS}")
    print(f"Source : {src.resolve()}")
    print(f"Output : {dst.resolve()}\n")

    all_ok: list[str] = []
    all_fail: list[str] = []

    # Top-level directory + every immediate subdirectory that contains wheels
    dirs_to_scan = [src] + sorted(d for d in src.iterdir() if d.is_dir())

    for src_sub in dirs_to_scan:
        if not list(src_sub.glob("*.whl")):
            continue
        rel = src_sub.relative_to(src)
        dst_sub = dst / rel if str(rel) != "." else dst
        print(f"[{src_sub}]  ->  [{dst_sub}]")
        ok, fail = process_directory(src_sub, dst_sub)
        all_ok.extend(ok)
        all_fail.extend(fail)
        print()

    print("=" * 60)
    print(f"Downloaded : {len(all_ok)}")
    print(f"Failed     : {len(all_fail)}")
    if all_fail:
        print("\nFailed packages:")
        for p in all_fail:
            print(f"  - {p}")
    else:
        print("\nAll packages downloaded successfully.")


if __name__ == "__main__":
    main()
