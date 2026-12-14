# Project State — `Agilent-MSO6034A`

## Current Goal
Build a modular Python SCPI automation library, CLI/Skill (and optional MCP server) for the Agilent MSO6034A mixed-signal oscilloscope to enable hardware-in-the-loop firmware debugging, piloted against `../ez80f91-sdio-mmc`.

## Completed Recently
- **Phase 0–2 Complete:** Core SCPI TCP driver, `POD1`/analog capture, PNG screenshots, SD bus decoder, `ez80f91_sdio` profile, and 9/9 `pytest` unit tests.
- **Pilot 1 PASS (`../ez80f91-sdio-mmc`):**
  - Identified and verified fix for `SD_SEND_CMD_BIT` Carry-flag bug.
  - Confirmed `CMD0` (`40 00 00 00 00 95`, `crc_ok: true`, `end_bit_ok: true`) on `D4`/`D5` and `557EAAE7333300FF` on `D3..D0` at `2 GSa/s`.

## Exact Next Step
Proceed to **Pilot 2 (Phase 4 in `../ez80f91-sdio-mmc`)**: once `../ez80f91-sdio-mmc` adds the ≤ 400 kHz init clock and SD init sequence (`CMD0` → `CMD8` → `ACMD41` → `CMD2` → `CMD3` → `CMD7` → `ACMD6`) and the SD card is inserted, capture and decode the live card responses (`R7`, `R3`, `R6`).

## Active Files
- `src/mso6034a/cli.py`
- `src/mso6034a/instrument.py`
- `src/mso6034a/decoders/sd_bus.py`
- `profiles/ez80f91_sdio.json`
- `doc/worklogs/2026-12-14_pilot1_cmd0_verified.md`
- `STATE.md`
