# Worklog: Pilot 3 — 4-Bit 512-Byte Sector Read Benchmark (`../ez80f91-sdio-mmc`)

- **Date:** 2026-12-14
- **Time:** 00:48 MST
- **Agent:** Antigravity
- **User:** Project owner

## Summary

- Added `SdDataBlock` and `decode_sd_4bit_blocks()` to `src/mso6034a/decoders/sd_bus.py` (4-lane CRC-16 verification + `rate_kbps` / `rate_kBps` throughput calculation) and wired it into `cli.py`.
- Added `test_decode_4bit_512byte_block_and_crc16` in `tests/test_sd_decoder.py` (**11/11** `pytest` passing).
- **Pilot 3 Live Capture (`192.168.0.172`, `500 µs/div`, `500 MSa/s`):**
  - `CMD17` (`51 00 01 00 00 0b`) → `R1` (`11 00 00 09 00 67`, `crc_ok: true`).
  - 512-byte 4-bit read block: `crc16_ok: true` (`[true, true, true, true]`), `0.995 ms` @ `1.19 MHz` `SCLK` = **`4,115.85 kbps` (`502.42 KB/s`)**.
