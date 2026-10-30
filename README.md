# CAPTURE.midiCSVwriter

> 📷 **MIDI HUI CSV Surface** 🎹 — a Python MIDI pass-through that sits between HUI control surfaces and an rtpMIDI session, keeps the surface's state in a CSV table, and a web page that draws that table as eight channel strips.

---

## 🧩 Architectural Role
* **Family**: Softapps · `CAPTURE` (data capture, ingestion and scrapers)
* **Category**: `Utilities` group, sub-group `Midi` (`display.json`)
* **Pipeline Stage**: none declared — `subGroup` "Midi" carries no stage number and there is no `stage` key.

---

## ⚙️ Repository Overview

| Path | What it is |
|---|---|
| `scripts/main.py` | The gateway. `load_devices()` reads every device's config and table first (seeding a missing table from `scripts/default/default_table.csv`). Per device: **pushes the CSV state to the surface** (faders from `pitchwheel_0`, button LEDs from every `note_led_on_0`–`15` row, knob LEDs from `control_change_6`), then runs three threads — surface → rtpMIDI, rtpMIDI → surface (both forward every message and update the state), and a CSV writer every 0.5 s. Any exit from the main loop (Ctrl+C included) sets the stop flag and joins them. |
| `scripts/midiParser.py` | Maps a `mido` message to a cell: row by name in column 8 (`pitchwheel_<ch//8>`, `control_change_<cc//8>`, `note_on_<n//8>` outgoing / `note_led_on_<n//8>` incoming, `lcd_line_0`/`1` for HUI LCD SysEx with header `00 00 66 05 00`), column = number mod 8. |
| `scripts/csvReader.py`, `scripts/csvWriter.py`, `scripts/Cell.py` | Read and write the whole table; a `(row, column)` cell. |
| `scripts/test_midi_csv_writer.py` | pytest suite — 9 tests over `Cell`, CSV round-trip, row lookup, pitchwheel/note-on/SysEx parsing, `load_devices()`. |
| `scripts/default/default_table.csv` | A blank table of the same shape; `load_devices()` copies it for a device whose table does not exist yet. |
| `hui_data.csv` | The live state table: 8 value columns + a row-name column — LCD lines, `pitchwheel_0`, `note_on_0`–`15`, `note_led_on_0`–`15`, `control_change_0`–`15`. |
| `config.ini` | `[Paths] PATH_TO_CSV_FILE_<n>` and `[MIDI] DEVICE_COUNT`, `MIDI_DEVICE_INPUT/OUTPUT_PORT_<n>`, `RTPMIDI_INPUT/OUTPUT_PORT_<n>` — port names as `mido` lists them on one particular machine (a Platform X+1 and an X-Touch-Ext). Device 1's table is `hui_data_1.csv`, seeded on first run. |
| `index.html` | The surface view. Fetches `./hui_data.csv` every 500 ms (cache-busted), draws eight strips: two LCD lines, REC/SOLO/MUTE/SEL lit from `note_led_on_0`–`3`, and a fader from `pitchwheel_0` (mido's signed −8192…8191 scaled to the track), plus a raw table of the whole CSV. A beacon goes red with "Offline / Error loading CSV" when the fetch fails. |

---

## 🚀 Usage & Integration
* **Run the gateway** — from this folder, because `config.ini` and the CSV paths are read relative to the working directory:
  ```bash
  pip install --user mido python-rtmidi
  python3 scripts/main.py
  ```
  Edit `config.ini` first: the port names must match `mido.get_input_names()` / `get_output_names()` on your machine, and every `PATH_TO_CSV_FILE_<n>` up to `DEVICE_COUNT` must be named (a missing file is seeded from the blank default).
* **Tests**: `python3 -m pytest scripts/test_midi_csv_writer.py` — 9 passed on 2026-10-30.
* **Web Portal Entry**: `display.json` → `kind: "web"`, `app: "index.html"`, id `MIDI_CSV_Writer`. The OS application walker finds `index.html` and lists it as a `web` app. The page reads the CSV beside it, so it shows live state only where the gateway writes into the same folder the page is served from; the copy baked into the WEB.Frontend-Assets image shows the committed `hui_data.csv`.
* **Ports / MQTT**: no network ports of its own; MIDI ports only. `display.json` names `APK.audio/Gui/Display/MIDI_CSV_Writer` as its display topic; nothing publishes or subscribes.
* **Remote Repository**: `https://github.com/LikeDotAudio/APK.softapp.CAPTURE.midiCSVwriter.git`

---

## 🏛 Philosophy
What the code actually does, in the ecosystem's vocabulary (`Documentation/🏛Philosophy`):

* **The table is the interface.** State has one shape — a CSV whose last column names the row — and every part reads it by row name, not by position: the gateway (`midiParser.get_row_index()`), the device initialiser (`init_device_from_state()`), and the page (`renderMatrix()`).
* **Pass-through first, observe second.** Every message is forwarded unchanged (`output_port.send(message)` in `listen_to_midi()`); the state update is a side effect, so the surface and the DAW keep talking even when a message maps to no cell.
* **The surface wakes up where it left off.** On start the gateway writes the stored faders and LEDs back to the hardware (`init_device_from_state()`).
* **Fail the whole start, not half of it.** Every device is loaded before any thread starts (`load_devices()`); any exit sets the stop flag.
* **A frame reads, it does not write.** `index.html` only fetches and draws; it sends nothing to MIDI — *a frame may not write to hardware*, kept.
* **Say when it is stale.** The page's beacon and "Offline / Error loading CSV" label replace the last good draw's timestamp when a fetch fails (`fetchCSV()`).
* **Keep going on a bad port.** A port that will not open is printed and that thread ends; the others carry on (`handle_midi_input()`).
* **Configuration is in `config.ini`, not in code** — port names and table paths are all there; the code holds only HUI wire constants (`UPDATE_LCD_CONSTANT`, `HUI_SYSEX_HEADER`).

---

## ⚠️ Known gaps
* The page reads only `hui_data.csv`; a second device's table has no view.
* Port names in `config.ini` are one machine's; elsewhere the threads print and end, and the gateway idles until Ctrl+C.

## 📚 Wiki
The depth — principles with their code anchors, architecture, delivery — is in [Documentation/README.md](Documentation/README.md).

## 🛣 Plans
Plans live only in `Documentation/🛣Roadmap/roadmap.htm` at the APK.audio root.

<!-- wiki:smoke -->
**Smoke test** — ❌ FAIL 1/2 since 2026-10-30 12:51 EDT — [results](Documentation/%F0%9F%A7%A9Manual%20and%20Artifacts/SMOKE.md)
<!-- /wiki:smoke -->
