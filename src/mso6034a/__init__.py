"""Agilent MSO6034A SCPI automation, waveform capture, and protocol decoding."""

from .instrument import AnalogWaveform, MSO6034A, PodWaveform, WaveformPreamble
from .transport import (
    MockTransport,
    ScpiError,
    ScpiTransport,
    ScopeTimeoutError,
    TcpSocketTransport,
)

__all__ = [
    "AnalogWaveform",
    "MSO6034A",
    "MockTransport",
    "PodWaveform",
    "ScpiError",
    "ScpiTransport",
    "ScopeTimeoutError",
    "TcpSocketTransport",
    "WaveformPreamble",
]
