"""High-level SCPI driver for the Agilent MSO6034A / DSO6034A oscilloscope."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import time
from typing import Any

import numpy as np

from .transport import ScpiError, ScpiTransport, ScopeTimeoutError

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
# Bit 3 (0x08) of :OPERegister:CONDition? is the Run state bit on Agilent 6000 Series.
OPER_RUN_BIT = 0x08


@dataclass(frozen=True)
class WaveformPreamble:
    """Parsed ``:WAVeform:PREamble?`` metadata for scaling time and voltage."""

    fmt: int
    acq_type: int
    points: int
    count: int
    x_increment: float
    x_origin: float
    x_reference: float
    y_increment: float
    y_origin: float
    y_reference: float

    @classmethod
    def from_scpi(cls, text: str) -> "WaveformPreamble":
        parts = [p.strip() for p in text.split(",")]
        if len(parts) < 10:
            raise ScpiError(f"Expected 10 preamble fields, got {len(parts)}: {text!r}")
        return cls(
            fmt=int(float(parts[0])),
            acq_type=int(float(parts[1])),
            points=int(float(parts[2])),
            count=int(float(parts[3])),
            x_increment=float(parts[4]),
            x_origin=float(parts[5]),
            x_reference=float(parts[6]),
            y_increment=float(parts[7]),
            y_origin=float(parts[8]),
            y_reference=float(parts[9]),
        )


@dataclass
class PodWaveform:
    """Captured 8-bit digital pod waveform (POD1 = D0..D7, POD2 = D8..D15)."""

    pod: int
    preamble: WaveformPreamble
    timestamps: np.ndarray
    raw: np.ndarray

    def channel(self, bit: int) -> np.ndarray:
        """Return a boolean array for bit ``0..7`` within this pod."""
        if not 0 <= bit <= 7:
            raise ValueError(f"Pod bit must be 0..7, got {bit}")
        return ((self.raw >> bit) & 1).astype(bool)

    def save_npz(self, path: str | Path) -> Path:
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(
            out,
            pod=np.array([self.pod], dtype=np.int32),
            timestamps=self.timestamps,
            raw=self.raw,
            x_increment=np.array([self.preamble.x_increment]),
            x_origin=np.array([self.preamble.x_origin]),
            x_reference=np.array([self.preamble.x_reference]),
        )
        return out

    @classmethod
    def load_npz(cls, path: str | Path) -> "PodWaveform":
        data = np.load(Path(path))
        x_inc = float(data["x_increment"][0])
        x_orig = float(data["x_origin"][0])
        x_ref = float(data["x_reference"][0])
        raw = data["raw"].astype(np.uint8)
        pre = WaveformPreamble(
            fmt=0,
            acq_type=0,
            points=len(raw),
            count=1,
            x_increment=x_inc,
            x_origin=x_orig,
            x_reference=x_ref,
            y_increment=1.0,
            y_origin=0.0,
            y_reference=0.0,
        )
        return cls(
            pod=int(data["pod"][0]),
            preamble=pre,
            timestamps=data["timestamps"],
            raw=raw,
        )


@dataclass
class AnalogWaveform:
    """Captured analog channel waveform scaled to Volts."""

    channel: int
    preamble: WaveformPreamble
    timestamps: np.ndarray
    volts: np.ndarray


class MSO6034A:
    """Facade for controlling and acquiring data from an Agilent MSO6034A."""

    def __init__(self, transport: ScpiTransport) -> None:
        self.transport = transport

    def identify(self) -> str:
        return self.transport.query("*IDN?")

    def options(self) -> list[str]:
        raw = self.transport.query("*OPT?")
        return [item.strip() for item in raw.split(",") if item.strip() and item.strip() != "0"]

    def drain_errors(self, max_reads: int = 32) -> list[tuple[int, str]]:
        """Drain the SCPI error queue until ``+0,"No error"``."""
        errors: list[tuple[int, str]] = []
        for _ in range(max_reads):
            resp = self.transport.query(":SYSTem:ERRor?")
            code_str, _, msg = resp.partition(",")
            code = int(code_str.strip())
            msg_clean = msg.strip().strip('"')
            if code == 0:
                break
            errors.append((code, msg_clean))
        return errors

    def save_setup(self) -> bytes:
        return self.transport.query_binary_block(":SYSTem:SETup?")

    def restore_setup(self, blob: bytes) -> None:
        header = f":SYSTem:SETup #8{len(blob):08d}".encode("ascii")
        self.transport.write_raw(header + blob + b"\n")

    def run(self) -> None:
        self.transport.write(":RUN")

    def stop(self) -> None:
        self.transport.write(":STOP")

    def single(self) -> None:
        self.transport.write(":SINGle")

    def operation_condition(self) -> int:
        return int(self.transport.query(":OPERegister:CONDition?"))

    def is_running(self) -> bool:
        return bool(self.operation_condition() & OPER_RUN_BIT)

    def wait_stopped(
        self,
        timeout: float = 5.0,
        poll_interval: float = 0.05,
        stop_on_timeout: bool = True,
    ) -> bool:
        """Poll ``:OPERegister:CONDition?`` bit 3 until acquisition stops.

        Avoids blocking ``*OPC?`` / ``:DIGitize`` queries that can hang TCP
        sockets if a trigger condition is never met.
        """
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if not self.is_running():
                return True
            time.sleep(poll_interval)
        if stop_on_timeout:
            self.stop()
        raise ScopeTimeoutError(f"Scope did not trigger/stop within {timeout:.2f}s")

    def capture_screenshot(self, path: str | Path, invert: bool = False) -> bytes:
        """Capture a PNG screenshot of the oscilloscope display."""
        if invert:
            self.transport.write(":HARDcopy:INKSaver ON")
        else:
            self.transport.write(":HARDcopy:INKSaver OFF")
        png = self.transport.query_binary_block(":DISPlay:DATA? PNG, SCReen, COLor")
        if not png.startswith(PNG_MAGIC):
            raise ScpiError(f"Invalid PNG header from :DISPlay:DATA?: {png[:16]!r}")
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(png)
        return png

    def configure_pod(self, pod: int = 1, threshold: float | str = 1.65, display: bool = True) -> None:
        if pod not in (1, 2):
            raise ValueError(f"Pod must be 1 or 2, got {pod}")
        self.transport.write(f":POD{pod}:DISPlay {'ON' if display else 'OFF'}")
        self.transport.write(f":POD{pod}:THReshold {threshold}")

    def configure_digital(self, channel: int, display: bool = True, label: str | None = None) -> None:
        if not 0 <= channel <= 15:
            raise ValueError(f"Digital channel must be 0..15, got {channel}")
        self.transport.write(f":DIGital{channel}:DISPlay {'ON' if display else 'OFF'}")
        if label is not None:
            self.transport.write(f':DIGital{channel}:LABel "{label}"')

    def configure_timebase(
        self, scale: float, position: float = 0.0, reference: str = "CENTER"
    ) -> None:
        self.transport.write(f":TIMebase:SCALe {scale}")
        self.transport.write(f":TIMebase:POSition {position}")
        self.transport.write(f":TIMebase:REFerence {reference}")

    def configure_edge_trigger(
        self, source: str, slope: str = "POS", sweep: str = "NORM"
    ) -> None:
        self.transport.write(":TRIGger:MODE EDGE")
        self.transport.write(f":TRIGger:EDGE:SOURce {source}")
        self.transport.write(f":TRIGger:EDGE:SLOPe {slope}")
        self.transport.write(f":TRIGger:SWEep {sweep}")

    def fetch_pod_waveform(
        self, pod: int = 1, mode: str = "RAW", points: str | int = "MAX"
    ) -> PodWaveform:
        """Fetch 8-bit digital pod samples.

        Selects ``:WAVeform:SOURce POD{pod}`` *before* querying
        ``:WAVeform:PREamble?`` so the preamble reflects the digital pod.
        """
        if pod not in (1, 2):
            raise ValueError(f"Pod must be 1 or 2, got {pod}")
        self.transport.write(f":WAVeform:SOURce POD{pod}")
        self.transport.write(":WAVeform:FORMat BYTE")
        self.transport.write(":WAVeform:UNSigned ON")
        self.transport.write(f":WAVeform:POINts:MODE {mode}")
        self.transport.write(f":WAVeform:POINts {points}")
        preamble = WaveformPreamble.from_scpi(self.transport.query(":WAVeform:PREamble?"))
        payload = self.transport.query_binary_block(":WAVeform:DATA?")
        raw = np.frombuffer(payload, dtype=np.uint8).copy()
        idx = np.arange(len(raw), dtype=np.float64)
        timestamps = (idx - preamble.x_reference) * preamble.x_increment + preamble.x_origin
        return PodWaveform(pod=pod, preamble=preamble, timestamps=timestamps, raw=raw)

    def fetch_analog_waveform(
        self, channel: int = 1, mode: str = "NORM", points: str | int = "MAX"
    ) -> AnalogWaveform:
        """Fetch an analog channel waveform scaled to Volts."""
        if channel not in (1, 2, 3, 4):
            raise ValueError(f"Analog channel must be 1..4, got {channel}")
        self.transport.write(f":WAVeform:SOURce CHANnel{channel}")
        self.transport.write(":WAVeform:FORMat BYTE")
        self.transport.write(":WAVeform:UNSigned ON")
        self.transport.write(f":WAVeform:POINts:MODE {mode}")
        self.transport.write(f":WAVeform:POINts {points}")
        preamble = WaveformPreamble.from_scpi(self.transport.query(":WAVeform:PREamble?"))
        payload = self.transport.query_binary_block(":WAVeform:DATA?")
        raw = np.frombuffer(payload, dtype=np.uint8).astype(np.float64)
        idx = np.arange(len(raw), dtype=np.float64)
        timestamps = (idx - preamble.x_reference) * preamble.x_increment + preamble.x_origin
        volts = (raw - preamble.y_reference) * preamble.y_increment + preamble.y_origin
        return AnalogWaveform(channel=channel, preamble=preamble, timestamps=timestamps, volts=volts)

    def status_summary(self) -> dict[str, Any]:
        """Collect a non-destructive snapshot of oscilloscope state."""
        return {
            "idn": self.identify(),
            "options": self.options(),
            "running": self.is_running(),
            "timebase_scale_s": float(self.transport.query(":TIMebase:SCALe?")),
            "trigger_mode": self.transport.query(":TRIGger:MODE?"),
            "trigger_source": self.transport.query(":TRIGger:EDGE:SOURce?"),
            "trigger_slope": self.transport.query(":TRIGger:EDGE:SLOPe?"),
            "pod1_display": self.transport.query(":POD1:DISPlay?") in ("1", "ON"),
            "pod1_threshold_v": float(self.transport.query(":POD1:THReshold?")),
            "errors": [{"code": c, "message": m} for c, m in self.drain_errors()],
        }
