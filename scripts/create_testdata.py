#!/usr/bin/env python3
"""Create reproducible test files for the TCP file transfer experiment."""

from __future__ import annotations

import argparse
from pathlib import Path


def positive_int(value: str) -> int:
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("value must be positive")
    return number


def create_large_file(path: Path, size_mb: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    block = bytes(i % 251 for i in range(1024 * 1024))
    with path.open("wb") as file:
        for _ in range(size_mb):
            file.write(block)


def main() -> int:
    parser = argparse.ArgumentParser(description="Create small and large test files.")
    parser.add_argument("--output-dir", default="data", help="directory to store generated files")
    parser.add_argument("--large-size-mb", type=positive_int, default=60, help="large file size in MiB")
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    small = output_dir / "test.txt"
    small.write_text(
        "Hello TCP Socket file transfer experiment.\nThis is a small test file.\n",
        encoding="utf-8",
    )

    large = output_dir / f"large_{args.large_size_mb}mb.bin"
    create_large_file(large, args.large_size_mb)

    print(f"created {small} ({small.stat().st_size} bytes)")
    print(f"created {large} ({large.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
