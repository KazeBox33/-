#!/usr/bin/env python3
"""Run the reproducible local experiment matrix.

The script starts a fresh server for each case, runs the client, stores logs,
and writes a JSON summary that can be used in the lab report.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SERVER = ROOT / "src" / "server.py"
CLIENT = ROOT / "src" / "client.py"
DATA_DIR = ROOT / "data"
LOG_DIR = ROOT / "logs"
DOWNLOAD_DIR = ROOT / "downloads"
RESULT_DIR = ROOT / "docs" / "results"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def parse_elapsed(log: str) -> float | None:
    match = re.search(r"elapsed=([0-9.]+)s", log)
    return float(match.group(1)) if match else None


def parse_saved_name(log: str) -> str | None:
    match = re.search(r"saved_as=(.+)", log)
    return match.group(1).strip() if match else None


def run_client(port: int, filename: str, chunk_size: int, tag: str) -> subprocess.CompletedProcess[str]:
    output_dir = DOWNLOAD_DIR / tag
    output_dir.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable,
        str(CLIENT),
        "127.0.0.1",
        filename,
        "--port",
        str(port),
        "--output-dir",
        str(output_dir),
        "--recv-size",
        str(chunk_size),
    ]
    completed = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, timeout=60)
    (LOG_DIR / f"client_{tag}.log").write_text(completed.stdout + completed.stderr, encoding="utf-8")
    return completed


def main() -> int:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
    RESULT_DIR.mkdir(parents=True, exist_ok=True)

    if not (DATA_DIR / "test.txt").exists() or not (DATA_DIR / "large_60mb.bin").exists():
        print("missing test data; run: python3 scripts/create_testdata.py", file=sys.stderr)
        return 2

    expected_hashes = {
        "test.txt": sha256(DATA_DIR / "test.txt"),
        "large_60mb.bin": sha256(DATA_DIR / "large_60mb.bin"),
    }
    cases = [
        ("small_64k", 19100, "test.txt", 64 * 1024),
        ("missing_64k", 19100, "missing.txt", 64 * 1024),
        ("large_4k", 19101, "large_60mb.bin", 4 * 1024),
        ("large_16k", 19102, "large_60mb.bin", 16 * 1024),
        ("large_64k", 19103, "large_60mb.bin", 64 * 1024),
        ("large_256k", 19104, "large_60mb.bin", 256 * 1024),
        ("large_1m", 19105, "large_60mb.bin", 1024 * 1024),
    ]
    results: list[dict[str, object]] = []

    for tag, port, filename, chunk_size in cases:
        server_log = LOG_DIR / f"server_{tag}.log"
        with server_log.open("w", encoding="utf-8") as server_output:
            server = subprocess.Popen(
                [
                    sys.executable,
                    str(SERVER),
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(port),
                    "--root",
                    str(DATA_DIR),
                    "--chunk-size",
                    str(chunk_size),
                ],
                cwd=ROOT,
                stdout=server_output,
                stderr=subprocess.STDOUT,
                text=True,
            )
            try:
                time.sleep(0.4)
                completed = run_client(port, filename, chunk_size, tag)
            finally:
                server.terminate()
                try:
                    server.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait(timeout=5)

        saved_name = parse_saved_name(completed.stdout)
        downloaded_path = DOWNLOAD_DIR / tag / saved_name if saved_name else None
        downloaded_hash = sha256(downloaded_path) if downloaded_path and downloaded_path.exists() else None
        expected_hash = expected_hashes.get(filename)
        results.append(
            {
                "case": tag,
                "filename": filename,
                "chunk_size": chunk_size,
                "returncode": completed.returncode,
                "elapsed_seconds": parse_elapsed(completed.stdout),
                "downloaded_hash": downloaded_hash,
                "expected_hash": expected_hash,
                "hash_match": downloaded_hash == expected_hash if downloaded_hash and expected_hash else False,
                "client_log": str((LOG_DIR / f"client_{tag}.log").relative_to(ROOT)),
                "server_log": str(server_log.relative_to(ROOT)),
            }
        )

    summary = RESULT_DIR / "experiment_summary.json"
    summary.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(summary)
    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
