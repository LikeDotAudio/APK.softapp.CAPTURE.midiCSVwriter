# CAPTURE.midiCSVwriter

> 📷 **MIDI HUI CSV Surface** 🎹 — a Python HUI translator that sits between HUI control surfaces and an rtpMIDI session on **PLUGIN.MIDI's bus topics** (PLUGIN.MIDI owns the ports), keeps the surface's state in a CSV table and publishes it retained on the bus, and a web page that draws that table as eight channel strips.

---

## 🧩 Architectural Role
* **Family**: Softapps · `CAPTURE` (data capture, ingestion and scrapers)
* **Category**: `Utilities` group, sub-group `Midi` (`display.json`)
* **Pipeline Stage**: none declared — `subGroup` "Midi" carries no stage number and there is no `stage` key.

---

## ⚙️ Repository Overview

| Path | What it is |
|---|---|
| `scripts/main.py` | The gateway. `read_config()` takes `config.ini` (untracked, per machine) beside the repo, else the tracked `config.ini.example`; `load_devices()` reads every device and its table first (paths relative to the config's folder, never the cwd; a missing table is seeded from `scripts/default/default_table.csv`). Then `run_bus` starts `bus_transport.run`: PLUGIN.MIDI owns every port and this process opens none. `initial_messages(state)` is the replay (faders from `pitchwheel_0`, LEDs from `note_led_on_0`–`15`, knob LEDs from `control_change_6`). Any exit sets the stop flag and joins every thread. |
| `scripts/bus_transport.py` | The HUI translator on the bus. Subscribes `APK.audio/System/Protocols/midi/Device/Input/#` and `…/Output/+/name`; resolves each configured port **name** to PLUGIN.MIDI's current `Dev{n}` from the retained `name` topics (`PortDirectory`); turns `Input/Dev{n}/Channel{c}/{Note,ControlChange,PitchBend,ProgramChange}` and `Input/Dev{n}/SysEx` (hex `F0 … F7`, the HUI LCD lines) into `mido` messages, updates the table, and forwards to `Output/Dev{m}/…` of the other side. Publishes each device's table retained at `<STATE_TOPIC>/Device<n>/state` (JSON `{device, surface, rows}`) on change, and writes the CSV every 0.5 s for the page. |
| `scripts/midiParser.py` | Maps a `mido` message to a cell: row by name in column 8 (`pitchwheel_<ch//8>`, `control_change_<cc//8>`, `note_on_<n//8>` outgoing / `note_led_on_<n//8>` incoming, `lcd_line_0`/`1` for HUI LCD SysEx with header `00 00 66 05 00`), column = number mod 8. |
| `scripts/csvReader.py`, `scripts/csvWriter.py`, `scripts/Cell.py` | Read and write the whole table; a `(row, column)` cell. |
| `scripts/default/rows.json` | **The row schema, defined once**: header, every row name in order, and the rows the page reads. `default_table.csv`, the parser and `index.html` are tested against it. |
| `scripts/test_*.py` | pytest — 29 tests: `Cell`, CSV round-trip, parsing, `load_devices()` (also from another cwd), the bus translation both ways (SysEx included) against PLUGIN.MIDI's own `vectors/midi_wire.json`, port-name resolution, the gateway's forwarding/replay/retained state with a fake client, the row schema. |
| `scripts/default/default_table.csv` | A blank table of the schema's shape; seeds a device table that does not exist yet. |
| `config.ini.example` | Tracked defaults: `[Bus] BROKER_HOST/PORT/STATE_TOPIC` (env `MQTT_HOST`/`MQTT_PORT` override; the session logs in from `APK_MQTT_USERNAME`/`APK_MQTT_PASSWORD` via `apkaudio_contracts.broker_auth`), `[Paths]`, `[MIDI]` port names (placeholders). Copy to `config.ini` and put this machine's port names there; `config.ini` and `hui_data*.csv` are gitignored. |
| `requirements.txt` | `paho-mqtt`, `mido` (message model only), `pytest`, pinned. |
| `index.html` | The surface view. Fetches `./hui_data.csv` (written by the gateway, not tracked) every 500 ms (cache-busted), draws eight strips: two LCD lines, REC/SOLO/MUTE/SEL lit from `note_led_on_0`–`3`, and a fader from `pitchwheel_0` (mido's signed −8192…8191 scaled to the track), plus a raw table of the whole CSV. A **transport bar** (⏪ ⏩ ⏹️ ▶️ ⏺️ 🔁 — Mackie-layout notes 91–95 and 86) is lit from `note_led_on_11`/`note_led_on_10`; with a bus, a click publishes `{note, velocity}` to `<surface root>/Device<n>/press` and the gateway forwards it to the DAW as a surface press (`BusGateway.on_press`). A 🏷️ **identity badge** in the header names the device: kept in the browser and retained on `<surface root>/Device<n>/name`. A 🎛️ **surface picker** beside it lists every `Device<n>/state` the gateway retains (labelled with its name); the strips, transport and badge follow the pick. A beacon goes red with "Offline / Error loading CSV" when the fetch fails. |

---

## 🚀 Usage & Integration
* **Run the gateway** — from any folder; paths are resolved against the repo:
  ```bash
  pip install --user -r requirements.txt
  cp config.ini.example config.ini      # then set this machine's port names
  python3 scripts/main.py               # on PLUGIN.MIDI's topics; opens no MIDI port
  ```
  With the bus transport, Plugin-MIDI must be up and the port names must match its retained `APK.audio/System/Protocols/midi/Device/{Input,Output}/Dev{n}/name`. HUI LCD SysEx crosses as `…/Dev{n}/SysEx` (hex).
* **Tests**: `python3 -m pytest -q scripts` — 29 passed on 2026-12-24. No broker or MIDI hardware needed.
* **Web Portal Entry**: `display.json` → `kind: "web"`, `app: "index.html"`, id `MIDI_CSV_Writer`. The OS application walker finds `index.html` and lists it as a `web` app. The page reads the CSV beside it, so it shows live state only where the gateway writes into the same folder the page is served from; the copy baked into the WEB.Frontend-Assets image has no table (none is tracked) and says "Offline".
* **Ports / MQTT**: no network ports of its own. Bus transport: subscribes PLUGIN.MIDI's `…/midi/Device/Input/#` and `…/Output/+/name`, publishes `…/midi/Device/Output/Dev{n}/…`, and publishes each surface's table retained at `APK.audio/Gui/Display/MIDI_CSV_Writer/Device<n>/state` — the `display.json` topic.
* **Remote Repository**: `https://github.com/LikeDotAudio/APK.softapp.CAPTURE.midiCSVwriter.git`

---

## 🏛 Philosophy
What the code actually does, in the ecosystem's vocabulary (`Documentation/🏛Philosophy`):

* **The table is the interface.** State has one shape — a CSV whose last column names the row — and every part reads it by row name, not by position: the gateway (`midiParser.get_row_index()`), the device initialiser (`initial_messages()`), and the page (`renderMatrix()`).
* **Pass-through first, observe second.** Every message is forwarded unchanged (`BusGateway.on_publish()`, `BusGateway.send()`); the state update is a side effect, so the surface and the DAW keep talking even when a message maps to no cell.
* **The surface wakes up where it left off.** On start the gateway writes the stored faders and LEDs back to the hardware (`initial_messages()`).
* **Fail the whole start, not half of it.** Every device is loaded before any thread starts (`load_devices()`); any exit sets the stop flag.
* **A frame reads, it does not write.** `index.html` only fetches and draws; it sends nothing to MIDI — *a frame may not write to hardware*, kept.
* **Say when it is stale.** The page's beacon and "Offline / Error loading CSV" label replace the last good draw's timestamp when a fetch fails (`fetchCSV()`).
* **An unknown port is dropped, not guessed** (`bus_transport.py` `send()`).
* **One owner per port.** PLUGIN.MIDI holds the ALSA ports; this gateway is a translator on its topics, and finds a port by its name, never by its enumeration index.
* **Configuration is in `config.ini`, not in code** — port names, transport, broker and table paths are all there (tracked defaults in `config.ini.example`); the code holds only HUI wire constants (`UPDATE_LCD_CONSTANT`, `HUI_SYSEX_HEADER`).

---

## ⚠️ Known gaps
* The page reads only `hui_data.csv`; a second device's table has no view.

## 📚 Wiki
The depth — principles with their code anchors, architecture, delivery — is in [Documentation/README.md](Documentation/README.md).

## 🛣 Plans
Plans live only in `Documentation/🛣Roadmap/roadmap.htm` at the APK.audio root.

<!-- wiki:smoke -->
**Smoke test** — ✅ PASS 3/3 since 2026-11-12 00:15 EST — [results](Documentation/%F0%9F%A7%A9Manual%20and%20Artifacts/SMOKE.md)
<!-- /wiki:smoke -->

## Manual, contracts, character, ideas

- [Manual](Documentation/🧩Manual%20and%20Artifacts/MANUAL.md) (Simplified Technical English)
- [Contracts](Documentation/🤝Standards%20and%20Protocols/CONTRACTS.md)
- [Character](Documentation/🏛Philosophy/CHARACTER.md)
- [Development ideas](Documentation/💡Notes%20and%20Ideas/DEVELOPMENT-IDEAS.md)
