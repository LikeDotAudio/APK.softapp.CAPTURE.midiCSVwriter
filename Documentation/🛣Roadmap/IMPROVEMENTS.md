# 🛣 Improvements — CAPTURE.midiCSVwriter (from the 2026-10-30 architecture audit)

What this repo should change to meet the standard, most valuable first. Source: [🔍Audits/ARCHITECTURE-AUDIT.md](../%F0%9F%94%8DAudits/ARCHITECTURE-AUDIT.md).
← [Roadmap](INDEX.md)

| # | Improvement | Category | Effort (S/M/L) | Evidence |
|---|---|---|---|---|
| 1 | Drop the `mido` fallback transport once PLUGIN.MIDI carries SysEx both ways (HUI LCD lines) — **Waiting on PLUGIN.MIDI (handoff filed)**. Everything else already runs on its topics. | Duplication Control / Boundary Integrity | S | `scripts/main.py` `run_mido`, `bus_transport.py` docstring |
| 2 | Have `index.html` subscribe to the retained `APK.audio/Gui/Display/MIDI_CSV_Writer/Device<n>/state` instead of polling the CSV — **Waiting on foundation W09** (`/FrontEnd/shared/apk-bus.js` not published yet). The gateway side is done. | Boundary Integrity / Coupling | S | `index.html` `fetchCSV()` |
