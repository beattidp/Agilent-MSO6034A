# Feature 01: SCPI Driver, Waveform Capture, and SD Bus Decoder

## Overview
Implements the core Python SCPI automation stack for the Agilent MSO6034A (`src/mso6034a/`) over raw TCP sockets (port `5025`), paired with an offline `MockTransport` for deterministic [`pytest`](https://docs.pytest.org/) regression testing.

## Modules
- `src/mso6034a/transport.py`: `ScpiTransport` ABC, `TcpSocketTransport`, `MockTransport`, and `parse_ieee4882_block()`.
- `src/mso6034a/instrument.py`: `MSO6034A` facade, `WaveformPreamble`, `PodWaveform` (`.npz` save/load + bit extraction), `AnalogWaveform`, non-blocking `:SINGle` + `:OPERegister:CONDition?` polling, `:SYSTem:SETup?` save/restore, and `:DISPlay:DATA? PNG, SCReen, COLor` screenshot capture.
- `src/mso6034a/decoders/sd_bus.py`: `crc7()`, `crc16_ccitt()`, `analyze_sclk()`, `decode_sd_commands()` (48-bit host/card frames with setup/hold timing), and `decode_sd_4bit_nibbles()`.
- `src/mso6034a/profiles.py` & `profiles/ez80f91_sdio.json`: Probe mapping for `../ez80f91-sdio-mmc` (`D0..D3=DAT0..DAT3`, `D4=CMD`, `D5=SCLK` on `POD1`).
- `src/mso6034a/cli.py`: `status`, `screenshot`, `capture-pod`, and `decode-sd` subcommands.
