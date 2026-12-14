# Proposal: Agilent MSO6034A Hardware-Debugging Automation

**Date:** 2026-12-13  
**Author:** Antigravity  
**Status:** Proposed — Pending Bench & Design Review  
**Pilot Target:** `../ez80f91-sdio-mmc`

---

## 1. Executive Summary & Motivation

During hardware/firmware co-development (e.g., bit-banged 4-bit SDIO/MMC on the Zilog eZ80F91), Antigravity can edit assembly/C, build, and flash target RAM in ~2.2 seconds (`pio run -t upload`), but cannot directly observe the physical bus. Today, the human operator must manually configure triggers, run single-shot captures, read timings off the oscilloscope screen, and describe or screenshot the result.

Automating the **Agilent MSO6034A** mixed-signal oscilloscope closes this hardware-in-the-loop (HIL) gap:

1. **Automated Trigger & Capture:** Configure timebase, channel thresholds, and edge/pattern triggers, arm `:SINGle`, flash/reset the target, and wait for acquisition completion without blocking.
2. **Deep-Memory Waveform & Screenshot Retrieval:** Pull raw `POD1`/`POD2` digital samples (`D0–D15`) and `CHAN1–4` analog samples for offline decoding, plus PNG screenshots for visual inspection and documentation.
3. **Software Protocol Decoding:** Decode 1-bit/4-bit SD bus transactions (`CMD`, `DAT3..DAT0`, CRC-7, 4-lane CRC-16, `DAT0` busy/status tokens) and measure `SCLK` frequency, duty cycle, and setup/hold margins directly in Python.
4. **Agent-Native Output:** Emit structured JSON summaries, `.npz` raw captures, and `.png` screenshots so Antigravity can autonomously diagnose firmware/hardware issues in a single edit-flash-capture-verify loop.

---

## 2. Agilent MSO6034A Capabilities & SCPI Interface

### 2.1 Hardware Capabilities Relevant to Firmware Debug
- **Analog Channels:** 4 channels (`CHAN1..CHAN4`), 300 MHz bandwidth, up to 2 GSa/s. Ideal for checking signal integrity, overshoot/ringing, rise times, and open-drain pull-up RC slopes on `SCLK`/`CMD`/`DAT0`.
- **Digital Channels:** 16 channels (`D0–D15` via `POD1` [`D0–D7`] and `POD2` [`D8–D15`]), MegaZoom III deep memory. Ideal for simultaneous capture of `SCLK`, `CMD`, `DAT3..DAT0`, and debug/GPIO strobes.
- **Triggering:** Edge, pattern, pulse-width, and protocol triggers across analog and digital channels.

### 2.2 Transport Comparison & Recommendation

| Transport | Library / Mechanism | Pros | Cons | Role |
| :--- | :--- | :--- | :--- | :--- |
| **Raw TCP Socket (port `5025`)** | Python stdlib `socket` | Zero external driver/udev setup; fast IEEE 488.2 binary block transfers; avoids interactive telnet port `5024` | No built-in service-request (SRQ) / device-clear out-of-band | **Primary (Recommended)** |
| **VXI-11 / LXI (LAN)** | [`python-vxi11`](https://github.com/python-ivi/python-vxi11) or [`pyvisa`](https://pyvisa.readthedocs.io/) + [`pyvisa-py`](https://pyvisa-py.readthedocs.io/) | Supports status-byte polling, `clear()`, and LXI discovery | Extra dependency; slightly more framing overhead | **Secondary** |
| **USBTMC (USB)** | [`pyvisa`](https://pyvisa.readthedocs.io/) + [`pyvisa-py`](https://pyvisa-py.readthedocs.io/) + [`pyusb`](https://github.com/pyusb/pyusb) (or `/dev/usbtmc*`) | Works without LAN/router | Requires Linux `udev` rule for Agilent VID `0x0957` and USB cable | **Tertiary** |
| **Mock Transport** | In-memory Python double | Deterministic, fast [`pytest`](https://docs.pytest.org/) CI/regression tests without live hardware | Does not test physical SCPI quirks | **Offline Testing** |

---

## 3. Proposed Software Architecture

All source code will live under `src/mso6034a/` with unit/regression tests under `tests/`, following modular OOP design:

```text
src/mso6034a/
├── __init__.py
├── transport.py        # ScpiTransport ABC, TcpSocketTransport, VisaTransport, MockTransport
├── instrument.py       # MSO6034A facade, setup save/restore, :SYSTem:ERRor? draining
├── analog.py           # CHAN1..4 coupling, scale, offset, probe attenuation
├── digital.py          # POD1/POD2 enable, logic thresholds, channel labels
├── timebase.py         # Main/delayed timebase, scale, position, reference
├── trigger.py          # Edge/pattern trigger config, :SINGle + :OPERegister:CONDition? polling
├── acquire.py          # Acquisition mode, sample rate, memory depth
├── measure.py          # Built-in SCPI measurements (freq, period, duty, rise, Vpp)
├── waveform.py         # Deep-memory RAW/MAXimum fetch, IEEE 488.2 block parser, POD unpacking
├── display.py          # PNG screenshot capture (:DISPlay:DATA? PNG, SCReen, COLor)
├── decoders/
│   ├── __init__.py
│   └── sd_bus.py       # 1-bit CMD/resp + CRC-7, 4-bit DAT3..0 + CRC-16, SCLK timing checks
└── cli.py              # CLI entry point (python -m mso6034a) + project profile loader
```

### 3.1 Key Design Safeguards
- **Non-Destructive Setup:** Save/restore scope state via `:SYSTem:SETup?` / `:SYSTem:SETup` when running automated checks, and drain `:SYSTem:ERRor?` after configuration batches.
- **Non-Blocking Trigger Polling:** Avoid blocking `*OPC?` or `:DIGitize` calls that can hang TCP sockets if a trigger never fires. Instead, issue `:SINGle` and poll `:OPERegister:CONDition?` (bit 3 = `Run` state) with a configurable timeout and `:STOP` fallback.
- **Deep-Memory Protocol Capture:** Issue `:STOP` before setting `:WAVeform:POINts:MODE RAW` (or `MAXimum`) so protocol decoders receive full-resolution samples rather than decimated display points. Parse `:WAVeform:PREamble?` for exact `XINCrement`, `XORIGIN`, `YINCrement`, and `YORIGIN`, and unpack `POD1`/`POD2` byte bitmasks into per-channel boolean arrays.
- **Documentation-Ready Screenshots:** Capture via `:DISPlay:DATA? PNG, SCReen, COLor`, with optional `:HARDcopy:INKSaver ON` for white-background captures suitable for `doc/walkthroughs/`.

### 3.2 Antigravity Integration Strategy
- **Stage 1 (CLI + Workspace Skill):** Provide `python -m mso6034a` with per-project YAML/JSON probe-mapping profiles. Commands emit machine-readable JSON summaries, `.png` screenshots, and `.npz` raw captures that Antigravity can inspect directly.
- **Stage 2 (Local MCP Server, Optional):** Wrap the driver in a lightweight [`mcp`](https://modelcontextprotocol.io/) server (`mso6034a-mcp`) exposing `scope_status`, `scope_configure`, `scope_arm_and_capture`, `scope_screenshot`, `scope_measure`, and `scope_decode_sd` across any workspace.

---

## 4. Pilot Assessment Plan: `../ez80f91-sdio-mmc`

`../ez80f91-sdio-mmc` is an ideal first pilot because it has a fast RAM-upload loop (`pio run -t upload`, ~2.23 s) on the full-sized `ez80f91_zdots` board (50 MHz, Z80 mode) with known pin assignments:
- `PB4` = `SCLK`
- `PB0` = `CMD`
- `PC7..PC4` = `DAT3..DAT0`
- ~30 mm jumper wires with 10 kΩ pull-ups

### Pilot Milestones
1. **Pilot 1 (Phase 3 Sign-Off — `CMD0` Verification):**
   - Arm `:SINGle` on `SCLK` rising edge, run `pio run -t upload` (`do_scope_test`), capture `PB0`/`PB4`, and assert decoded `CMD0` bytes `40 00 00 00 00 95`, valid CRC-7, `SCLK` ≤ 400 kHz, and setup/hold margin.
2. **Pilot 2 (Phase 4 — SD Initialization Sequence):**
   - Capture and decode `CMD0` → `CMD8` → `ACMD41` → `CMD2` → `CMD3` → `CMD7` → `ACMD6`, verifying card responses (`R7`, `R3`, `R6`), open-drain behavior, and bus-turnaround cycles.
3. **Pilot 3 (Phase 5 — 4-Bit Sector Transfers):**
   - Capture `CMD17` (read) and `CMD24` (write) on `DAT3..DAT0`, verifying nibble order, 2 clocks/byte timing, 4-lane CRC-16, `DAT0` `010` CRC status token, and analog `CHAN1`/`CHAN2` edge/overshoot quality.

### Value Assessment Criteria
- **Turnaround Time:** Total seconds from `pio run -t upload` to decoded JSON + PNG result.
- **Defect Detection Accuracy:** Ability to catch bit-order, CRC, timing, or pull-up issues without manual scope inspection.
- **Agent Autonomy:** Number of firmware debug iterations Antigravity can complete independently.

---

## 5. Phased Implementation Roadmap

| Phase | Scope | Key Deliverables |
| :--- | :--- | :--- |
| **Phase 0** | Bench Bring-Up | Verify LAN IP/port `5025` (or USBTMC) connectivity, `*IDN?` response, and `ez80f91-sdio-mmc` probe mapping |
| **Phase 1** | Core Driver & Mock Tests | `transport.py`, `instrument.py`, `trigger.py`, `display.py`, `pytest` suite with `MockTransport` |
| **Phase 2** | Waveform & SD Decoder | `waveform.py` (`POD1`/`POD2` + analog), `measure.py`, `decoders/sd_bus.py`, `cli.py` |
| **Phase 3** | `ez80f91-sdio-mmc` Pilot | Execute Pilot 1–3 against live hardware; log findings and tune trigger/memory settings |
| **Phase 4** | Reusable Skill / MCP | Package workspace Antigravity Skill and (if warranted) `mso6034a-mcp` server |

---

## 6. Open Questions / Bench Details Needed Before Phase 0

1. **Primary Connection:** Will the MSO6034A be connected over **LAN** (if so, what is its IP/hostname?) or **USB (USBTMC)**?
2. **Probe-to-Pin Mapping:** Which `D0–D15` digital channels and `CHAN1–4` analog channels are currently connected to `PB4` (`SCLK`), `PB0` (`CMD`), and `PC7..PC4` (`DAT3..DAT0`) on `ez80f91_zdots`?
3. **Integration Preference:** Should we start with **Stage 1 (CLI + Workspace Skill)** for rapid iteration during the pilot, or go directly to **Stage 2 (MCP Server)**?
