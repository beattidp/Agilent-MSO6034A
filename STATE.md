# Project State — `Agilent-MSO6034A`

## Current Goal
Build a modular Python SCPI automation library, CLI/Skill (and optional MCP server) for the Agilent MSO6034A mixed-signal oscilloscope to enable hardware-in-the-loop firmware debugging, piloted against `../ez80f91-sdio-mmc`.

## Completed Recently
- **Phase 0–2 Complete:** Core SCPI TCP driver, `POD1`/analog capture, PNG screenshots, SD bus decoder, `ez80f91_sdio` profile, and 9/9 `pytest` unit tests.
- **Pilot 1 PASS (`../ez80f91-sdio-mmc`):**
  - Identified and verified fix for `SD_SEND_CMD_BIT` Carry-flag bug.
  - Confirmed `CMD0` (`40 00 00 00 00 95`, `crc_ok: true`, `end_bit_ok: true`) on `D4`/`D5` and `557EAAE7333300FF` on `D3..D0` at `2 GSa/s`.

- **Pilot 2 (In Progress):** Captured and decoded live SD card `R7` response (`08 00 00 01 aa 13`, `crc_ok: true`, `181.16 kHz`) to `CMD8` (`48 00 00 01 aa 87`) from `../ez80f91-sdio-mmc`.

## Exact Next Step
Proceed with **Pilot 2** as `../ez80f91-sdio-mmc` completes `ACMD41` → `CMD2` → `CMD3` → `CMD7` → `ACMD6` (4-bit mode), then **Pilot 3** (`CMD17`/`CMD24` 4-bit sector transfers).

## Active Files
- `src/mso6034a/cli.py`
- `src/mso6034a/instrument.py`
- `src/mso6034a/decoders/sd_bus.py`
- `profiles/ez80f91_sdio.json`
- `doc/worklogs/2026-12-14_pilot1_cmd0_verified.md`
- `STATE.md`
