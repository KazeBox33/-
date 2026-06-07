"""Shared helpers for the TCP file transfer experiment."""

from __future__ import annotations

import json
import socket
import struct
from typing import Any


HEADER_STRUCT = struct.Struct("!I")
MAX_HEADER_SIZE = 1024 * 1024


class ProtocolError(RuntimeError):
    """Raised when the peer sends malformed protocol data."""


def recvall(sock: socket.socket, size: int) -> bytes:
    chunks: list[bytes] = []
    remaining = size
    while remaining > 0:
        chunk = sock.recv(remaining)
        if not chunk:
            raise ProtocolError("connection closed unexpectedly")
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def send_json(sock: socket.socket, payload: dict[str, Any]) -> None:
    raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    if len(raw) > MAX_HEADER_SIZE:
        raise ProtocolError("JSON header is too large")
    sock.sendall(HEADER_STRUCT.pack(len(raw)))
    sock.sendall(raw)


def recv_json(sock: socket.socket) -> dict[str, Any]:
    header_size = HEADER_STRUCT.unpack(recvall(sock, HEADER_STRUCT.size))[0]
    if header_size <= 0 or header_size > MAX_HEADER_SIZE:
        raise ProtocolError(f"invalid JSON header size: {header_size}")
    raw = recvall(sock, header_size)
    try:
        value = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ProtocolError("invalid JSON header") from exc
    if not isinstance(value, dict):
        raise ProtocolError("JSON header must be an object")
    return value
