# Worklog: Pilot 1 PASS — `CMD0` Verified on MSO6034A

- **Date:** 2026-12-14
- **Time:** 00:24 MST
- **Agent:** Antigravity
- **User:** Project owner

## Summary

- Diagnosed `D4` (`CMD`) stuck-LOW in `../ez80f91-sdio-mmc/src/sd4bit_lowlevel.s` (`SD_SEND_CMD_BIT` cleared Carry with `and CMD_MASK_INV` before `jr nc, 1f`).
- After applying the fix and uploading live (`pio run -t upload`, 2.21 s), re-ran `decode-sd --live --arm --timebase-scale 10e-6 --trigger-src DIG0 --slope NEG --mode RAW` on `192.168.0.172`:
  - **`CMD0` (`D4`/`D5`):** `40 00 00 00 00 95` (`crc_ok: true`, `end_bit_ok: true`, `min_setup_s: 217.5 ns`, `min_hold_s: 522.5 ns`).
  - **`DAT3..DAT0` (`D3..D0`):** `557EAAE7333300FF`.
  - **`SCLK` (`D5`):** `1.35 MHz` median.
- **Pilot 1 Assessment:** Automated SCPI capture + software SD decode closed the hardware-in-the-loop debug loop in seconds, directly identifying and verifying the firmware fix.
