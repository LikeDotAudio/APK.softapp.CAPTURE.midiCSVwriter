# 🔍 Architecture audit — CAPTURE.midiCSVwriter (2026-10-30)

Audited against the APK.audio multi-repo architecture standard: coupling, boundaries, duplication, contracts.
← [Audits](INDEX.md) · Improvements: [🛣Roadmap/IMPROVEMENTS.md](../%F0%9F%9B%A3Roadmap/IMPROVEMENTS.md)

## Bounded context
A HUI translator: a Python gateway (`scripts/main.py`, `scripts/bus_transport.py`) forwards MIDI between hardware surfaces and an rtpMIDI session over PLUGIN.MIDI's bus topics (a `mido` port transport remains as the SysEx fallback), keeps surface state in a table published retained on the bus and written as CSV, and `index.html` polls that CSV to draw eight channel strips. Whole repo read.

## Context map
| Talks to | How (topic / endpoint / file / import) | Relationship |
|---|---|---|
| PLUGIN.MIDI | subscribes `APK.audio/System/Protocols/midi/Device/Input/#`, `…/Output/+/name`; publishes `…/Output/Dev{n}/Channel{c}/…` (`scripts/bus_transport.py`) | Customer (conformist to its topics) |
| MIDI hardware + rtpMIDI | only with `--transport mido`: `mido` ports named in `config.ini` | Direct vendor protocol (fallback for SysEx) |
| Bus readers | retained `APK.audio/Gui/Display/MIDI_CSV_Writer/Device<n>/state` (JSON) | Published Language |
| Its own page | subscribes the retained state through `/FrontEnd/shared/apk-bus.js`; polls `hui_data.csv` only where there is no broker | Published Language (CSV as fallback) |
| OS launcher | `display.json` (`app`, `topic: APK.audio/Gui/Display/MIDI_CSV_Writer`) | Conformist to the launcher manifest |

## Scorecard
| Category | Score (0–3) | Finding |
|---|---|---|
| Coupling & Cohesion | 3 | No reach into other repos; paths resolve against the repo; the gateway talks to PLUGIN.MIDI only through its topics. |
| Boundary Integrity | 3 | Translation (`bus_transport.py`) is split from the paho loop and from `mido` port I/O; the page reads the retained bus state, the CSV only as a no-broker fallback. |
| Duplication Control | 2 | PLUGIN.MIDI owns the ports by default; the `mido` port transport stays only until PLUGIN.MIDI carries SysEx (handoff filed). |
| Testing & Contracts | 3 | 23 pytest tests incl. the bus translation against PLUGIN.MIDI's topic shapes and a row schema both sides are checked against; one local command. |
| Change management | 2 | Live state and per-machine config untracked, `config.ini.example` and pinned `requirements.txt`; still no version or tags. |
Score key: 3 meets the standard · 2 minor gaps · 1 significant gaps · 0 absent / violated.

## Findings
1. **GOOD: small, separable modules with tests.** `Cell.py`, `csvReader.py`, `csvWriter.py`, `midiParser.py`, `bus_transport.py` are single-purpose; 23 tests cover parsing, the CSV round trip, `load_devices()`, the bus translation and the row schema; `main.py` joins its threads on any exit.
2. **SysEx fallback — waiting on PLUGIN.MIDI (handoff filed).** HUI LCD SysEx cannot cross the bus (PLUGIN.MIDI republishes a SysEx status as `Raw/{status}` with one byte and has no SysEx output), so `--transport mido` still opens ports itself for a bench that needs the LCDs. It cannot run beside Plugin-MIDI on the same ALSA ports.
3. **No version or tags — Needs owner: publishing release tags.**
