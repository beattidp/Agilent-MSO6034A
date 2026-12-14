# Project State — `Agilent-MSO6034A`

## Current Goal
Build a modular Python SCPI automation library, CLI/Skill (and optional MCP server) for the Agilent MSO6034A mixed-signal oscilloscope to enable hardware-in-the-loop firmware debugging, piloted against `../ez80f91-sdio-mmc`.

## Completed Recently
- Authored automation proposal: `doc/plans/2026-12-13_mso6034a_automation_proposal.md`.
- Logged initial worklog: `doc/worklogs/2026-12-13_initial_proposal.md`.

## Open Decisions / Bench Details Needed
1. Primary transport: LAN (IP/hostname, port `5025`) vs USB (USBTMC).
2. Current MSO6034A probe-to-pin mapping for `../ez80f91-sdio-mmc` (`D0–D15` and `CHAN1–4`).
3. Integration preference: Stage 1 (CLI + Workspace Skill) first vs Stage 2 (MCP Server) directly.

## Exact Next Step
Review the proposal and confirm the three bench/design details above, then begin **Phase 0 (Bench Bring-Up)** to verify `*IDN?` connectivity.

## Active Files
- `doc/plans/2026-12-13_mso6034a_automation_proposal.md`
- `doc/worklogs/2026-12-13_initial_proposal.md`
- `STATE.md`
