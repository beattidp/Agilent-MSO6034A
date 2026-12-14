# Project State — `Agilent-MSO6034A`

## Current Goal
Build a modular Python SCPI automation library, CLI/Skill (and optional MCP server) for the Agilent MSO6034A mixed-signal oscilloscope to enable hardware-in-the-loop firmware debugging, piloted against `../ez80f91-sdio-mmc`.

## Completed Recently
- **Phase 0–2 Complete:** Core SCPI TCP driver, `POD1`/analog capture, PNG screenshots, SD bus decoder, `ez80f91_sdio` profile, and 9/9 `pytest` unit tests.
- **Pilot 1 (Card-Free) Live Capture:**
  - Verified `DAT3..DAT0` (`D3..D0`) decodes `557EAAE7333300FF` (`test_buffer`) 100% accurately at 2 GSa/s (`200,000` points).
  - Measured `SCLK` (`D5`) at **1.22 MHz** median (unthrottled 50 MHz eZ80 bit-bang).
  - Identified that `CMD` (`D4` / `PB0`) is currently stuck LOW (`00 00 00 00 00 00`) on the bench.

## Exact Next Step
1. Check `PB0` ↔ `D4` probe/jumper/pull-up on `ez80f91_zdots`, then re-run `decode-sd --live --arm --timebase-scale 10e-6 --trigger-src DIG0 --slope NEG --mode RAW` to confirm `CMD0` (`40 00 00 00 00 95`, `crc_ok: true`).
2. Before inserting the SD card for Phase 4 in `../ez80f91-sdio-mmc`, add a ≤ 400 kHz `SCLK` delay loop for card initialization (`CMD0`..`ACMD6`).

## Active Files
- `src/mso6034a/cli.py`
- `src/mso6034a/instrument.py`
- `src/mso6034a/decoders/sd_bus.py`
- `profiles/ez80f91_sdio.json`
- `doc/worklogs/2026-12-13_pilot1_cmd0_verification.md`
- `STATE.md`
