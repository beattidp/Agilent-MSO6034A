# Project State — `Agilent-MSO6034A`

## Current Goal
Build a modular Python SCPI automation library, CLI/Skill (and optional MCP server) for the Agilent MSO6034A mixed-signal oscilloscope to enable hardware-in-the-loop firmware debugging, piloted against `../ez80f91-sdio-mmc`.

## Completed Recently
- **Phase 0–2 Complete:**
  - Verified live LAN SCPI connectivity to `192.168.0.172:5025` (`DSO6034A`, fw `06.00.0004`, `MSO` + `mem8M`).
  - Implemented `src/mso6034a/` (`transport.py`, `instrument.py`, `profiles.py`, `cli.py`, `decoders/sd_bus.py`) and `profiles/ez80f91_sdio.json`.
  - Added `tests/test_transport.py` and `tests/test_sd_decoder.py` (9/9 passing).
  - Verified non-destructive live `status`, `screenshot`, and `decode-sd --live --mode NORM`.

## Exact Next Step
Begin **Phase 3 (Pilot 1 in `../ez80f91-sdio-mmc`)**: arm `:SINGle` on `DIG5` (`SCLK`) or `DIG4` (`CMD`), run `pio run -t upload` in `../ez80f91-sdio-mmc`, and capture/decode `CMD0` (`40 00 00 00 00 95`).

## Active Files
- `src/mso6034a/transport.py`
- `src/mso6034a/instrument.py`
- `src/mso6034a/decoders/sd_bus.py`
- `src/mso6034a/cli.py`
- `profiles/ez80f91_sdio.json`
- `tests/test_transport.py`
- `tests/test_sd_decoder.py`
- `STATE.md`
