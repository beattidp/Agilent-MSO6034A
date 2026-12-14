"""Offline unit tests for SCPI transport, IEEE 488.2 block parsing, and MSO6034A driver."""

from pathlib import Path
import numpy as np
import pytest

from mso6034a import (
    MSO6034A,
    MockTransport,
    PodWaveform,
    ScpiError,
    ScopeTimeoutError,
)
from mso6034a.transport import parse_ieee4882_block


def _make_reader(blob: bytes):
    pos = 0

    def read_exact(n: int) -> bytes:
        nonlocal pos
        chunk = blob[pos : pos + n]
        pos += len(chunk)
        return chunk

    return read_exact


def test_parse_ieee4882_block_valid() -> None:
    payload = b"\x89PNG\r\n\x1a\nhello"
    raw = f"#8{len(payload):08d}".encode("ascii") + payload + b"\n"
    assert parse_ieee4882_block(_make_reader(raw)) == payload


def test_parse_ieee4882_block_malformed_header() -> None:
    with pytest.raises(ScpiError):
        parse_ieee4882_block(_make_reader(b"BAD"))


def test_drain_errors() -> None:
    t = MockTransport()
    t.enqueue_text(
        ":SYSTem:ERRor?",
        '-113,"Undefined header"',
        '+0,"No error"',
    )
    scope = MSO6034A(t)
    assert scope.drain_errors() == [(-113, "Undefined header")]


def test_wait_stopped_success_and_timeout() -> None:
    t = MockTransport()
    t.enqueue_text(":OPERegister:CONDition?", "+8", "+8", "+0")
    scope = MSO6034A(t)
    assert scope.wait_stopped(timeout=1.0, poll_interval=0.001) is True

    t2 = MockTransport()
    t2.enqueue_text(":OPERegister:CONDition?", "+8", "+8", "+8")
    scope2 = MSO6034A(t2)
    with pytest.raises(ScopeTimeoutError):
        scope2.wait_stopped(timeout=0.01, poll_interval=0.005)
    assert ":STOP" in t2.commands


def test_fetch_pod_waveform_and_npz_roundtrip(tmp_path: Path) -> None:
    t = MockTransport()
    t.enqueue_text(":WAVeform:PREamble?", "0,0,4,1,1.0E-6,0.0,0,1.0,0.0,0")
    t.enqueue_binary(":WAVeform:DATA?", bytes([0x00, 0x20, 0x30, 0x10]))
    scope = MSO6034A(t)

    wf = scope.fetch_pod_waveform(pod=1, mode="RAW", points="MAX")
    assert wf.pod == 1
    assert np.array_equal(wf.channel(5), np.array([False, True, True, False]))
    assert np.array_equal(wf.channel(4), np.array([False, False, True, True]))

    npz_path = wf.save_npz(tmp_path / "pod1.npz")
    loaded = PodWaveform.load_npz(npz_path)
    assert np.array_equal(loaded.raw, wf.raw)
    assert np.allclose(loaded.timestamps, wf.timestamps)
