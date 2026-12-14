# Worklog: Pilot 1 Card-Free Live Capture (`../ez80f91-sdio-mmc`)

- **Date:** 2026-12-13
- **Time:** 21:30 MST
- **Agent:** Antigravity
- **User:** Project owner

## Summary

- Updated `.gitignore` to exclude `__pycache__/`, `*.pyc`, `.pytest_cache/`, `*.egg-info/`, and `doc/reference/*.pdf`, and untracked previously committed `.pyc` files.
- Added `--timebase-scale`, `--arm`, `--trigger-src`, `--slope`, and `--wait-timeout` to `decode-sd` in `src/mso6034a/cli.py`, plus `dat4_nibble_count` / `dat4_nibbles_hex` reporting when `DAT0..DAT3` are present in the profile.
- Verified `pytest -v`: **9/9 passed** in 0.19 s.
- Executed **Pilot 1 (card-free)** live capture on `192.168.0.172:5025` (`--timebase-scale 10e-6 --trigger-src DIG0 --slope NEG --mode RAW`, 200,000 points @ 2 GSa/s):
  - **`SCLK` (`D5`):** 101 rising edges captured, median frequency **1.22 MHz** (unthrottled 50 MHz eZ80 bit-bang; will need ≤ 400 kHz delay loop in `../ez80f91-sdio-mmc` before Phase 4 card insertion).
  - **`DAT3..DAT0` (`D3..D0`):** Decoded `557EAAE7333300FF` — **100% exact** match for `test_buffer` (`0x55, 0x7E, 0xAA, 0xE7, 0x33, 0x33, 0x00, 0xFF`).
  - **`CMD` (`D4` / `PB0`):** Read as `00 00 00 00 00 00` (stuck LOW with a single brief glitch) instead of `CMD0` (`40 00 00 00 00 95`), indicating a physical `PB0`/`D4` probe or pull-up/wiring issue on the bench.
