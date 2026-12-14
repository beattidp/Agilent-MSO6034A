"""Software decoder for 1-bit SD command/response and 4-bit SDIO data buses.

Designed for hardware-in-the-loop verification of bit-banged SD/MMC firmware
(e.g. ``ez80f91-sdio-mmc``) using deep-memory ``POD1`` captures.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Sequence

import numpy as np


def crc7(data: bytes) -> int:
    """Compute the 7-bit SD CRC-7 (polynomial ``x^7 + x^3 + 1``, ``0x09``).

    In an SD 48-bit command/response frame, the 6th byte is ``(crc7(data[:5]) << 1) | 0x01``.
    """
    crc = 0
    for byte in data:
        for bit_idx in range(7, -1, -1):
            crc <<= 1
            in_bit = (byte >> bit_idx) & 1
            if ((crc >> 7) & 1) ^ in_bit:
                crc ^= 0x09
            crc &= 0x7F
    return crc


def crc16_ccitt(bits: Sequence[int]) -> int:
    """Compute the 16-bit SD per-lane CRC-16 (``x^16 + x^12 + x^5 + 1``, ``0x1021``)."""
    crc = 0
    for bit in bits:
        msb = (crc >> 15) & 1
        crc = ((crc << 1) & 0xFFFF)
        if msb ^ (bit & 1):
            crc ^= 0x1021
    return crc


@dataclass(frozen=True)
class SdFrame:
    """Decoded 48-bit SD command or short response frame."""

    direction: str
    cmd_index: int
    argument: int
    raw_bytes: bytes
    crc7_rx: int
    crc7_calc: int
    crc_ok: bool
    end_bit_ok: bool
    start_time_s: float
    end_time_s: float
    sclk_freq_hz: float
    min_setup_s: float | None
    min_hold_s: float | None

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["raw_hex"] = self.raw_bytes.hex(" ")
        del d["raw_bytes"]
        return d


def _rising_edges(signal: np.ndarray) -> np.ndarray:
    return np.flatnonzero((~signal[:-1]) & signal[1:]) + 1


def _any_edges(signal: np.ndarray) -> np.ndarray:
    return np.flatnonzero(signal[:-1] != signal[1:]) + 1


def analyze_sclk(timestamps: np.ndarray, sclk: np.ndarray) -> dict[str, Any]:
    """Summarize ``SCLK`` frequency and duty cycle from a digital capture."""
    rising = _rising_edges(sclk)
    falling = np.flatnonzero(sclk[:-1] & (~sclk[1:])) + 1
    if len(rising) < 2:
        return {
            "rising_edges": int(len(rising)),
            "freq_hz_median": None,
            "freq_hz_min": None,
            "freq_hz_max": None,
            "duty_cycle_median": None,
        }

    periods = np.diff(timestamps[rising])
    valid_p = periods[periods > 0]
    freqs = 1.0 / valid_p if len(valid_p) > 0 else np.array([], dtype=np.float64)

    duties: list[float] = []
    for i in range(len(rising) - 1):
        t_r0 = timestamps[rising[i]]
        t_r1 = timestamps[rising[i + 1]]
        f_after = falling[(falling > rising[i]) & (falling < rising[i + 1])]
        if len(f_after) > 0 and t_r1 > t_r0:
            duties.append(float((timestamps[f_after[0]] - t_r0) / (t_r1 - t_r0)))

    return {
        "rising_edges": int(len(rising)),
        "freq_hz_median": float(np.median(freqs)) if len(freqs) else None,
        "freq_hz_min": float(np.min(freqs)) if len(freqs) else None,
        "freq_hz_max": float(np.max(freqs)) if len(freqs) else None,
        "duty_cycle_median": float(np.median(duties)) if duties else None,
    }


def decode_sd_commands(
    timestamps: np.ndarray,
    sclk: np.ndarray,
    cmd: np.ndarray,
) -> list[SdFrame]:
    """Decode 48-bit SD commands and responses sampled on ``SCLK`` rising edges."""
    rising = _rising_edges(sclk)
    if len(rising) < 48:
        return []

    sampled_cmd = cmd[rising].astype(np.uint8)
    cmd_edges_t = timestamps[_any_edges(cmd)]

    frames: list[SdFrame] = []
    idx = 0
    n_edges = len(sampled_cmd)
    last_host_cmd: int | None = None

    while idx + 48 <= n_edges:
        # Look for start bit (0)
        if sampled_cmd[idx] != 0:
            idx += 1
            continue

        tx_bit = int(sampled_cmd[idx + 1])
        direction = "host_cmd" if tx_bit == 1 else "card_resp"
        is_r2 = (direction == "card_resp") and (last_host_cmd in (2, 9, 10))
        bit_len = 136 if is_r2 else 48
        if idx + bit_len > n_edges:
            break

        bits = sampled_cmd[idx : idx + bit_len]
        nbytes = bit_len // 8
        raw = bytearray(nbytes)
        for b_i in range(nbytes):
            val = 0
            for bit_pos in range(8):
                val = (val << 1) | int(bits[b_i * 8 + bit_pos])
            raw[b_i] = val
        raw_bytes = bytes(raw)

        cmd_index = raw_bytes[0] & 0x3F
        argument = int.from_bytes(raw_bytes[1:5], "big")
        crc7_rx = (raw_bytes[-1] >> 1) & 0x7F
        crc7_calc = crc7(raw_bytes[1:-1] if is_r2 else raw_bytes[:-1])
        end_bit_ok = bool(raw_bytes[-1] & 0x01)

        frame_rising = rising[idx : idx + bit_len]
        t_start = float(timestamps[frame_rising[0]])
        t_end = float(timestamps[frame_rising[-1]])
        periods = np.diff(timestamps[frame_rising])
        valid_p = periods[periods > 0]
        sclk_freq_hz = float(1.0 / np.median(valid_p)) if len(valid_p) else 0.0

        min_setup: float | None = None
        min_hold: float | None = None
        if len(cmd_edges_t) > 0:
            t_edges = timestamps[frame_rising]
            # Nearest CMD transition strictly before and strictly after each SCLK rising edge
            pos = np.searchsorted(cmd_edges_t, t_edges, side="left")
            before_mask = pos > 0
            if np.any(before_mask):
                setup_vals = t_edges[before_mask] - cmd_edges_t[pos[before_mask] - 1]
                min_setup = float(np.min(setup_vals))
            pos_after = np.searchsorted(cmd_edges_t, t_edges, side="right")
            after_mask = pos_after < len(cmd_edges_t)
            if np.any(after_mask):
                hold_vals = cmd_edges_t[pos_after[after_mask]] - t_edges[after_mask]
                min_hold = float(np.min(hold_vals))

        frames.append(
            SdFrame(
                direction=direction,
                cmd_index=cmd_index,
                argument=argument,
                raw_bytes=raw_bytes,
                crc7_rx=crc7_rx,
                crc7_calc=crc7_calc,
                crc_ok=(crc7_rx == crc7_calc),
                end_bit_ok=end_bit_ok,
                start_time_s=t_start,
                end_time_s=t_end,
                sclk_freq_hz=sclk_freq_hz,
                min_setup_s=min_setup,
                min_hold_s=min_hold,
            )
        )
        if direction == "host_cmd":
            last_host_cmd = cmd_index
        else:
            last_host_cmd = None
        idx += bit_len

    return frames


def decode_sd_4bit_nibbles(
    timestamps: np.ndarray,
    sclk: np.ndarray,
    dat0: np.ndarray,
    dat1: np.ndarray,
    dat2: np.ndarray,
    dat3: np.ndarray,
) -> np.ndarray:
    """Sample 4-bit ``DAT3..DAT0`` nibbles on every ``SCLK`` rising edge."""
    rising = _rising_edges(sclk)
    if len(rising) == 0:
        return np.array([], dtype=np.uint8)
    return (
        (dat3[rising].astype(np.uint8) << 3)
        | (dat2[rising].astype(np.uint8) << 2)
        | (dat1[rising].astype(np.uint8) << 1)
        | dat0[rising].astype(np.uint8)
    )
