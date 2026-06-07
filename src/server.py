#!/usr/bin/env python3
"""TCP file transfer server for the computer networking experiment."""

from __future__ import annotations

import argparse
import hashlib
import os
import socket
import ssl
import sys
import time
from pathlib import Path

from protocol import ProtocolError, recv_json, send_json


DEFAULT_CHUNK_SIZE = 64 * 1024


def positive_int(value: str) -> int:
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("value must be positive")
    return number


def safe_file_path(root: Path, requested_name: str) -> Path:
    candidate = (root / requested_name).resolve()
    root = root.resolve()
    if root != candidate and root not in candidate.parents:
        raise FileNotFoundError("path traversal is not allowed")
    if not candidate.is_file():
        raise FileNotFoundError(requested_name)
    return candidate


def file_sha256(path: Path, chunk_size: int) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while True:
            chunk = file.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def progress_line(sent: int, total: int, started_at: float) -> str:
    percent = 100.0 if total == 0 else sent * 100 / total
    elapsed = max(time.perf_counter() - started_at, 1e-9)
    speed = sent / elapsed / 1024 / 1024
    return f"progress={percent:6.2f}% sent={sent}/{total} bytes speed={speed:.2f} MiB/s"


def handle_client(
    conn: socket.socket,
    address: tuple[str, int],
    root: Path,
    chunk_size: int,
    stats: dict[str, int],
) -> None:
    peer = f"{address[0]}:{address[1]}"
    print(f"[server] client connected: {peer}", flush=True)
    try:
        request = recv_json(conn)
        filename = str(request.get("filename", "")).strip()
        if not filename:
            raise FileNotFoundError("empty filename")

        try:
            path = safe_file_path(root, filename)
        except FileNotFoundError as exc:
            send_json(conn, {"ok": False, "error": f"file not found: {exc}"})
            print(f"[server] error for {peer}: file not found: {filename}", flush=True)
            return

        total_size = path.stat().st_size
        checksum = file_sha256(path, chunk_size)
        send_json(
            conn,
            {
                "ok": True,
                "filename": path.name,
                "size": total_size,
                "sha256": checksum,
                "chunk_size": chunk_size,
            },
        )

        sent = 0
        next_report = 0
        started_at = time.perf_counter()
        with path.open("rb") as file:
            while True:
                data = file.read(chunk_size)
                if not data:
                    break
                conn.sendall(data)
                sent += len(data)
                if total_size and sent >= next_report:
                    print(f"[server] {peer} {progress_line(sent, total_size, started_at)}", flush=True)
                    next_report += max(total_size // 10, chunk_size)

        elapsed = time.perf_counter() - started_at
        stats["files"] += 1
        stats["bytes"] += sent
        print(
            f"[server] completed for {peer}: file={path.name} bytes={sent} "
            f"elapsed={elapsed:.4f}s cumulative_files={stats['files']} "
            f"cumulative_bytes={stats['bytes']}",
            flush=True,
        )
    except (OSError, ProtocolError, ValueError) as exc:
        print(f"[server] error for {peer}: {exc}", flush=True)
    finally:
        conn.close()
        print(f"[server] connection closed: {peer}", flush=True)


def build_ssl_context(certfile: str, keyfile: str) -> ssl.SSLContext:
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(certfile=certfile, keyfile=keyfile)
    return context


def serve(args: argparse.Namespace) -> None:
    root = Path(args.root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    stats = {"files": 0, "bytes": 0}
    ssl_context = build_ssl_context(args.certfile, args.keyfile) if args.ssl else None

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((args.host, args.port))
        server.listen(args.backlog)
        print(
            f"[server] listening on {args.host}:{args.port} root={root} "
            f"chunk_size={args.chunk_size} ssl={bool(ssl_context)}",
            flush=True,
        )
        while True:
            try:
                conn, address = server.accept()
                if ssl_context is not None:
                    conn = ssl_context.wrap_socket(conn, server_side=True)
                handle_client(conn, address, root, args.chunk_size, stats)
            except KeyboardInterrupt:
                print("\n[server] stopped by user", flush=True)
                return


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="TCP file transfer server")
    parser.add_argument("--host", default="0.0.0.0", help="IP address to bind")
    parser.add_argument("--port", type=positive_int, default=9000, help="TCP port to listen on")
    parser.add_argument("--root", default=".", help="directory containing files to send")
    parser.add_argument("--chunk-size", type=positive_int, default=DEFAULT_CHUNK_SIZE, help="bytes per file block")
    parser.add_argument("--backlog", type=positive_int, default=5, help="listen backlog")
    parser.add_argument("--ssl", action="store_true", help="enable TLS/SSL")
    parser.add_argument("--certfile", default="server.crt", help="server certificate for TLS")
    parser.add_argument("--keyfile", default="server.key", help="server private key for TLS")
    return parser.parse_args(argv)


if __name__ == "__main__":
    serve(parse_args(sys.argv[1:]))
