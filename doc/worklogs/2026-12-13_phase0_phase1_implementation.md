# Worklog: Phase 0–2 Core Driver, SD Decoder & Live Smoke Test

- **Date:** 2026-12-13
- **Time:** 21:19 MST
- **Agent:** Antigravity
- **User:** Project owner

## Summary

- **Phase 0 (Bench Bring-Up):** Verified LAN SCPI connectivity to `192.168.0.172:5025` (`AGILENT TECHNOLOGIES,DSO6034A,MY44001052,06.00.0004`, options `MSO, mem8M, MST, E00`).
- **Phase 1–2 (Core Driver & SD Decoder):**
  - Installed `numpy`, `pytest`, and `setuptools` into the `Agilent-MSO6034A` pyenv virtualenv and configured `pyproject.toml` + `requirements.txt`.
  - Implemented `src/mso6034a/` (`transport.py`, `instrument.py`, `profiles.py`, `cli.py`, `decoders/sd_bus.py`) and `profiles/ez80f91_sdio.json`.
  - Added 9 offline unit/regression tests in `tests/test_transport.py` and `tests/test_sd_decoder.py` — all 9 passed (`pytest -v`, 0.24 s).
- **Non-Destructive Live Smoke Test:**
  - `status`: returned clean JSON with `errors: []`.
  - `screenshot`: captured 26,159-byte PNG.
  - `decode-sd --live --mode NORM`: fetched 1,000 `POD1` samples at 50 MSa/s and reported `SCLK` stats (16 rising edges, ~1.11 MHz median).
