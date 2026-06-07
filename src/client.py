#!/usr/bin/env python3
"""TCP file transfer client for the computer networking experiment."""

from __future__ import annotations

import argparse
import hashlib
import socket
import ssl
import sys
import time
from datetime import datetime
from pathlib import Path

from protocol import ProtocolError, recv_json, recvall, send_json


DEFAULT_TIMEOUT = 15.0


def positive_int(value: str) -> int:
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("value must be positive")
    return number


def unique_output_name(original: str, output_dir: Path) -> Path:
    base = Path(original).name
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    return output_dir / f"{stamp}_{base}"


def print_progress(received: int, total: int, started_at: float) -> None:
    percent = 100.0 if total == 0 else received * 100 / total
    elapsed = max(time.perf_counter() - started_at, 1e-9)
    speed = received / elapsed / 1024 / 1024
    print(f"[client] progress={percent:6.2f}% received={received}/{total} bytes speed={speed:.2f} MiB/s", flush=True)


def build_client_socket(args: argparse.Namespace) -> socket.socket:
    raw = socket.create_connection((args.host, args.port), timeout=args.timeout)
    if not args.ssl:
        return raw
    context = ssl.create_default_context()
    if args.insecure:
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
    return context.wrap_socket(raw, server_hostname=args.host)


def download(args: argparse.Namespace) -> int:
    output_dir = Path(args.output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = unique_output_name(args.filename, output_dir)

    started_at = time.perf_counter()
    digest = hashlib.sha256()
    try:
        with build_client_socket(args) as sock:
            sock.settimeout(args.timeout)
            send_json(sock, {"filename": args.filename})
            response = recv_json(sock)
            if not response.get("ok"):
                print(f"[client] error: {response.get('error', 'unknown server error')}", flush=True)
                return 2

            total_size = int(response["size"])
            expected_hash = str(response.get("sha256", ""))
            received = 0
            next_report = 0
            with output_path.open("wb") as file:
                while received < total_size:
                    block_size = min(args.recv_size, total_size - received)
                    data = recvall(sock, block_size)
                    file.write(data)
                    digest.update(data)
                    received += len(data)
                    if total_size and received >= next_report:
                        print_progress(received, total_size, started_at)
                        next_report += max(total_size // 10, args.recv_size)

            elapsed = time.perf_counter() - started_at
            actual_hash = digest.hexdigest()
            if expected_hash and actual_hash != expected_hash:
                print(
                    f"[client] error: checksum mismatch expected={expected_hash} actual={actual_hash}",
                    flush=True,
                )
                output_path.unlink(missing_ok=True)
                return 3

            print(f"[client] saved_as={output_path.name}", flush=True)
            print(f"[client] total_bytes={received}", flush=True)
            print(f"[client] sha256={actual_hash}", flush=True)
            print(f"[client] elapsed={elapsed:.4f}s", flush=True)
            return 0
    except (OSError, TimeoutError, ProtocolError, ValueError) as exc:
        print(f"[client] error: {exc}", flush=True)
        output_path.unlink(missing_ok=True)
        return 1


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="TCP file transfer client")
    parser.add_argument("host", help="server IP address")
    parser.add_argument("filename", help="remote file name to download")
    parser.add_argument("--port", type=positive_int, default=9000, help="server TCP port")
    parser.add_argument("--output-dir", default=".", help="directory used to save the downloaded file")
    parser.add_argument("--recv-size", type=positive_int, default=64 * 1024, help="bytes read from socket each time")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT, help="socket timeout in seconds")
    parser.add_argument("--ssl", action="store_true", help="enable TLS/SSL")
    parser.add_argument("--insecure", action="store_true", help="skip TLS certificate verification for experiments")
    return parser.parse_args(argv)


if __name__ == "__main__":
    raise SystemExit(download(parse_args(sys.argv[1:])))
