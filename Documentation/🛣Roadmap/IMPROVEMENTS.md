# 🛣 Improvements — CAPTURE.midiCSVwriter (from the 2026-10-30 architecture audit)

What this repo should change to meet the standard, most valuable first. Source: [🔍Audits/ARCHITECTURE-AUDIT.md](../%F0%9F%94%8DAudits/ARCHITECTURE-AUDIT.md).
← [Roadmap](INDEX.md)

| # | Improvement | Category | Effort (S/M/L) | Evidence |
|---|---|---|---|---|
| 1 | Drop the `mido` fallback transport once PLUGIN.MIDI carries SysEx both ways (HUI LCD lines) — **Waiting on PLUGIN.MIDI (handoff filed)**. Everything else already runs on its topics. | Duplication Control / Boundary Integrity | S | `scripts/main.py` `run_mido`, `bus_transport.py` docstring |
