"""SCPI transport abstractions for the Agilent MSO6034A.

Provides a common :class:`ScpiTransport` interface with:
- :class:`TcpSocketTransport`: Raw TCP socket on port 5025 (zero-driver LAN).
- :class:`MockTransport`: Deterministic in-memory double for offline ``pytest`` runs.
- :func:`parse_ieee4882_block`: Exact IEEE 488.2 definite-length binary block parser.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections import deque
import socket
from typing import Callable


class ScpiError(RuntimeError):
    """Raised when the oscilloscope reports a SCPI error or malformed response."""


class ScopeTimeoutError(TimeoutError):
    """Raised when an acquisition or socket operation exceeds its timeout."""


def parse_ieee4882_block(read_exact: Callable[[int], bytes]) -> bytes:
    """Parse an IEEE 488.2 definite-length arbitrary binary block.

    Format: ``#<ndigits><length><payload>[\\n]``
    Validated on Agilent DSO6034A (fw 06.00.0004), where both
    ``:DISPlay:DATA?`` and ``:SYSTem:SETup?`` return ``#8<8-digit-len><bytes>\\n``.

    Args:
        read_exact: Callable returning exactly *n* bytes from the underlying stream.

    Returns:
        The raw binary payload without header or trailing newline.
    """
    hdr = read_exact(2)
    if len(hdr) < 2 or hdr[0:1] != b"#":
        raise ScpiError(f"Expected IEEE 488.2 block header '#', got {hdr!r}")

    ndigits_char = hdr[1:2]
    if not ndigits_char.isdigit() or ndigits_char == b"0":
        raise ScpiError(f"Unsupported IEEE 488.2 length-of-length digit: {hdr!r}")

    ndigits = int(ndigits_char.decode("ascii"))
    len_bytes = read_exact(ndigits)
    if len(len_bytes) < ndigits or not len_bytes.isdigit():
        raise ScpiError(f"Malformed IEEE 488.2 byte count: {len_bytes!r}")

    nbytes = int(len_bytes.decode("ascii"))
    payload = read_exact(nbytes)
    if len(payload) != nbytes:
        raise ScpiError(
            f"Truncated IEEE 488.2 block: expected {nbytes} bytes, got {len(payload)}"
        )

    # Consume the trailing newline terminator emitted by Agilent 6000 Series scopes.
    trailing = read_exact(1)
    if trailing not in (b"\n", b"\r", b""):
        raise ScpiError(f"Unexpected trailing byte after binary block: {trailing!r}")

    return payload


class ScpiTransport(ABC):
    """Abstract base class for SCPI instrument transports."""

    @abstractmethod
    def write(self, command: str) -> None:
        """Send a SCPI command that does not return a response."""

    @abstractmethod
    def query(self, command: str) -> str:
        """Send a SCPI query and return the stripped ASCII response."""

    @abstractmethod
    def query_binary_block(self, command: str) -> bytes:
        """Send a SCPI query and return an IEEE 488.2 binary block payload."""

    def write_raw(self, data: bytes) -> None:
        """Send raw bytes (e.g., ``:SYSTem:SETup #8...``) to the instrument."""
        raise NotImplementedError("write_raw is not implemented for this transport")

    @abstractmethod
    def close(self) -> None:
        """Close the underlying transport connection."""

    def __enter__(self) -> "ScpiTransport":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()


class TcpSocketTransport(ScpiTransport):
    """Raw TCP socket SCPI transport (default port 5025).

    Uses ``TCP_NODELAY`` so short SCPI commands are dispatched immediately without
    Nagle buffering delays.
    """

    def __init__(self, host: str, port: int = 5025, timeout: float = 5.0) -> None:
        self.host = host
        self.port = port
        self.timeout = timeout
        self._sock: socket.socket = socket.create_connection((host, port), timeout=timeout)
        self._sock.settimeout(timeout)
        self._sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

    def _read_exact(self, nbytes: int) -> bytes:
        if nbytes == 0:
            return b""
        buf = bytearray()
        while len(buf) < nbytes:
            try:
                chunk = self._sock.recv(nbytes - len(buf))
            except socket.timeout as exc:
                raise ScopeTimeoutError(
                    f"Timed out reading {nbytes} bytes from {self.host}:{self.port}"
                ) from exc
            if not chunk:
                raise ScpiError(f"Socket closed by {self.host}:{self.port} mid-transfer")
            buf.extend(chunk)
        return bytes(buf)

    def _read_line(self) -> str:
        buf = bytearray()
        while not buf.endswith(b"\n"):
            try:
                chunk = self._sock.recv(4096)
            except socket.timeout as exc:
                raise ScopeTimeoutError(
                    f"Timed out waiting for SCPI response from {self.host}:{self.port}"
                ) from exc
            if not chunk:
                break
            buf.extend(chunk)
        return bytes(buf).decode("ascii", errors="replace").strip()

    def write(self, command: str) -> None:
        payload = command.rstrip("\r\n").encode("ascii") + b"\n"
        self._sock.sendall(payload)

    def write_raw(self, data: bytes) -> None:
        self._sock.sendall(data)

    def query(self, command: str) -> str:
        self.write(command)
        return self._read_line()

    def query_binary_block(self, command: str) -> bytes:
        self.write(command)
        return parse_ieee4882_block(self._read_exact)

    def close(self) -> None:
        try:
            self._sock.close()
        except OSError:
            pass


class MockTransport(ScpiTransport):
    """Deterministic in-memory SCPI transport for offline unit and regression tests."""

    def __init__(self) -> None:
        self.commands: list[str] = []
        self.raw_writes: list[bytes] = []
        self._text_queues: dict[str, deque[str]] = {}
        self._binary_queues: dict[str, deque[bytes]] = {}
        self.closed = False

    def enqueue_text(self, command: str, *responses: str) -> None:
        """Queue one or more ASCII responses for an exact SCPI query string."""
        q = self._text_queues.setdefault(command, deque())
        q.extend(responses)

    def enqueue_binary(self, command: str, *payloads: bytes) -> None:
        """Queue one or more binary block payloads for an exact SCPI query string."""
        q = self._binary_queues.setdefault(command, deque())
        q.extend(payloads)

    def write(self, command: str) -> None:
        self.commands.append(command)

    def write_raw(self, data: bytes) -> None:
        self.raw_writes.append(data)

    def query(self, command: str) -> str:
        self.commands.append(command)
        q = self._text_queues.get(command)
        if not q:
            raise KeyError(f"MockTransport has no queued text response for {command!r}")
        return q.popleft()

    def query_binary_block(self, command: str) -> bytes:
        self.commands.append(command)
        q = self._binary_queues.get(command)
        if not q:
            raise KeyError(f"MockTransport has no queued binary response for {command!r}")
        return q.popleft()

    def close(self) -> None:
        self.closed = True
