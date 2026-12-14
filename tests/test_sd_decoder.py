"""Offline unit tests for software SD bus command/response and 4-bit nibble decoding."""

import numpy as np

from mso6034a.decoders.sd_bus import (
    analyze_sclk,
    crc16_ccitt,
    crc7,
    decode_sd_4bit_blocks,
    decode_sd_4bit_nibbles,
    decode_sd_commands,
)


def _synth_sd_stream(
    frames_bytes: list[bytes],
    sclk_hz: float = 200_000.0,
    sample_hz: float = 10_000_000.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Synthesize SCLK and CMD waveforms with idle-high gaps between frames."""
    samples_per_half = int(round(sample_hz / (2.0 * sclk_hz)))
    sclk_list: list[int] = []
    cmd_list: list[int] = []

    # Idle high before first frame
    sclk_list.extend([0] * (samples_per_half * 4))
    cmd_list.extend([1] * (samples_per_half * 4))

    for frame in frames_bytes:
        for byte in frame:
            for bit_idx in range(7, -1, -1):
                bit = (byte >> bit_idx) & 1
                # Setup before rising edge (SCLK low), then hold after rising edge (SCLK high)
                sclk_list.extend([0] * samples_per_half + [1] * samples_per_half)
                cmd_list.extend([bit] * (samples_per_half * 2))
        # Idle gap
        sclk_list.extend([0] * (samples_per_half * 4))
        cmd_list.extend([1] * (samples_per_half * 4))

    n = len(sclk_list)
    timestamps = np.arange(n, dtype=np.float64) / sample_hz
    return timestamps, np.array(sclk_list, dtype=bool), np.array(cmd_list, dtype=bool)


def test_decode_cmd0_and_timing() -> None:
    cmd0 = bytes.fromhex("40 00 00 00 00 95")
    t, sclk, cmd = _synth_sd_stream([cmd0], sclk_hz=200_000.0)
    stats = analyze_sclk(t, sclk)
    assert abs(stats["freq_hz_median"] - 200_000.0) < 1.0

    frames = decode_sd_commands(t, sclk, cmd)
    assert len(frames) == 1
    f = frames[0]
    assert f.direction == "host_cmd"
    assert f.cmd_index == 0
    assert f.argument == 0
    assert f.crc_ok is True
    assert f.end_bit_ok is True
    assert f.min_setup_s is not None and f.min_setup_s > 0
    assert f.min_hold_s is not None and f.min_hold_s > 0


def test_decode_cmd8_and_r7_response() -> None:
    cmd8 = bytes.fromhex("48 00 00 01 AA 87")
    r7_body = bytes.fromhex("08 00 00 01 AA")
    r7 = r7_body + bytes([(crc7(r7_body) << 1) | 0x01])

    t, sclk, cmd = _synth_sd_stream([cmd8, r7], sclk_hz=250_000.0)
    frames = decode_sd_commands(t, sclk, cmd)
    assert len(frames) == 2
    assert frames[0].direction == "host_cmd"
    assert frames[0].cmd_index == 8
    assert frames[0].argument == 0x000001AA
    assert frames[0].crc_ok is True

    assert frames[1].direction == "card_resp"
    assert frames[1].cmd_index == 8
    assert frames[1].argument == 0x000001AA
    assert frames[1].crc_ok is True


def test_decode_corrupted_crc_flagged() -> None:
    bad_cmd0 = bytes.fromhex("40 00 00 00 00 97")  # CRC bit flipped
    t, sclk, cmd = _synth_sd_stream([bad_cmd0])
    frames = decode_sd_commands(t, sclk, cmd)
    assert len(frames) == 1
    assert frames[0].crc_ok is False


def test_decode_4bit_nibbles() -> None:
    sclk = np.array([0, 1, 1, 0, 1, 1, 0], dtype=bool)
    dat0 = np.array([0, 1, 1, 0, 0, 0, 0], dtype=bool)
    dat1 = np.array([0, 0, 0, 0, 1, 1, 0], dtype=bool)
    dat2 = np.array([0, 1, 1, 0, 0, 0, 0], dtype=bool)
    dat3 = np.array([0, 0, 0, 0, 1, 1, 0], dtype=bool)
    t = np.arange(len(sclk), dtype=np.float64) * 1e-6
    nibbles = decode_sd_4bit_nibbles(t, sclk, dat0, dat1, dat2, dat3)
    assert np.array_equal(nibbles, np.array([0x5, 0xA], dtype=np.uint8))


def test_decode_cmd2_r2_and_cmd3() -> None:
    cmd2_body = bytes.fromhex("42 00 00 00 00")
    cmd2 = cmd2_body + bytes([(crc7(cmd2_body) << 1) | 0x01])
    cid_payload = bytes(range(1, 16))
    r2 = bytes([0x3F]) + cid_payload + bytes([(crc7(cid_payload) << 1) | 0x01])
    cmd3_body = bytes.fromhex("43 00 00 00 00")
    cmd3 = cmd3_body + bytes([(crc7(cmd3_body) << 1) | 0x01])

    t, sclk, cmd = _synth_sd_stream([cmd2, r2, cmd3], sclk_hz=200_000.0)
    frames = decode_sd_commands(t, sclk, cmd)
    assert len(frames) == 3
    assert frames[0].cmd_index == 2
    assert frames[1].direction == "card_resp"
    assert len(frames[1].raw_bytes) == 17
    assert frames[1].crc_ok is True
    assert frames[1].end_bit_ok is True
    assert frames[2].cmd_index == 3
    assert frames[2].crc_ok is True


def test_decode_4bit_512byte_block_and_crc16() -> None:
    payload = bytes((i & 0xFF) for i in range(512))
    data_nibs: list[int] = []
    for b in payload:
        data_nibs.append((b >> 4) & 0x0F)
        data_nibs.append(b & 0x0F)

    lane_crcs = [
        crc16_ccitt([((n >> lane) & 1) for n in data_nibs]) for lane in range(4)
    ]
    crc_nibs: list[int] = []
    for bit_pos in range(15, -1, -1):
        nib = 0
        for lane in range(4):
            nib |= ((lane_crcs[lane] >> bit_pos) & 1) << lane
        crc_nibs.append(nib)

    stream_nibs = [0xF, 0xF, 0x0] + data_nibs + crc_nibs + [0xF, 0xF]
    sclk_list: list[int] = []
    dat_lists: list[list[int]] = [[], [], [], []]
    for nib in stream_nibs:
        sclk_list.extend([0, 1])
        for lane in range(4):
            bit = (nib >> lane) & 1
            dat_lists[lane].extend([bit, bit])

    sample_hz = 2_000_000.0  # 1 MHz SCLK
    t = np.arange(len(sclk_list), dtype=np.float64) / sample_hz
    blocks = decode_sd_4bit_blocks(
        t,
        np.array(sclk_list, dtype=bool),
        np.array(dat_lists[0], dtype=bool),
        np.array(dat_lists[1], dtype=bool),
        np.array(dat_lists[2], dtype=bool),
        np.array(dat_lists[3], dtype=bool),
    )
    assert len(blocks) == 1
    blk = blocks[0]
    assert blk.block_len == 512
    assert blk.crc16_ok is True
    assert blk.end_bit_ok is True
    assert blk.rate_kbps > 3500.0
