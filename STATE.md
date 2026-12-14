# Project State — `Agilent-MSO6034A`

## Current Goal
Build a modular Python SCPI automation library, CLI/Skill (and optional MCP server) for the Agilent MSO6034A mixed-signal oscilloscope to enable hardware-in-the-loop firmware debugging, piloted against `../ez80f91-sdio-mmc`.

## Completed Recently
- **Phase 0–2 Complete:** Core SCPI TCP driver (`192.168.0.172:5025`), `POD1`/analog capture, PNG screenshots, SD bus decoder, `ez80f91_sdio` profile, and `pytest` unit tests.
- **Pilot 1 PASS (`../ez80f91-sdio-mmc`):** Identified and verified fix for `SD_SEND_CMD_BIT` Carry-flag bug; confirmed `CMD0` (`40 00 00 00 00 95`, `crc_ok: true`) on `D4`/`D5` and `557EAAE7333300FF` on `D3..D0`.
- **Pilot 2 PASS:** Added 136-bit `R2` decoder support and `--timebase-pos`, and verified full `../ez80f91-sdio-mmc` SDHC initialization (`CMD55`/`ACMD41`/`CMD2`+`R2`/`CMD3`+`R6`/`CMD7`+`R1b`) live.
- **Pilot 3 PASS:** Added 4-bit 512-byte block + 4-lane CRC-16 + throughput decoder (`decode_sd_4bit_blocks`), verified live `CMD17` read (`4,115.85 kbps` / `502.42 KB/s`, `crc16_ok: true`), **11/11** `pytest` passing.

## In Progress / Blockers
- None blocking. Local commits in `Agilent-MSO6034A` and `../ez80f91-sdio-mmc` are not yet pushed upstream.

## Exact Next Step
All three pilot milestones (`Pilot 1–3`) against `../ez80f91-sdio-mmc` are complete. Next: package an Antigravity workspace skill or optional `mso6034a-mcp` server if desired.

## Active Files
- `src/mso6034a/cli.py`
- `src/mso6034a/instrument.py`
- `src/mso6034a/decoders/sd_bus.py`
- `profiles/ez80f91_sdio.json`
- `doc/features/01_scpi_driver_and_sd_decoder.md`
- `doc/worklogs/2026-12-14_pilot3_sector_rw_benchmarks.md`
- `STATE.md`
