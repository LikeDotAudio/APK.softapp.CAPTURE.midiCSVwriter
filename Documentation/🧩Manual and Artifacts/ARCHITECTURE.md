# Architecture — CAPTURE.midiCSVwriter

A HUI translator on the bus, a state table, and a page that draws it. PLUGIN.MIDI owns the MIDI ports; this gateway only translates.

## Use it

```bash
cd PODS/POD.THIN/Softapps/CAPTURE/CAPTURE.midiCSVwriter   # or anywhere: paths resolve against the repo
pip install --user -r requirements.txt
cp config.ini.example config.ini                          # per machine, untracked: set the port names
python3 scripts/main.py                                   # bus transport (default); Ctrl+C stops every thread
python3 -m pytest -q scripts                              # 26 tests, no broker, no hardware
```

`config.ini`: `[Bus] BROKER_HOST`, `BROKER_PORT`, `STATE_TOPIC` (env `MQTT_HOST`/`MQTT_PORT` win), `[MIDI] DEVICE_COUNT` and per device `n` the four port names, `[Paths] PATH_TO_CSV_FILE_<n>`. With `bus` the names are matched against PLUGIN.MIDI's retained `…/midi/Device/{Input,Output}/Dev{n}/name`. Without a `config.ini` the tracked `config.ini.example` is read.

Open `index.html` from a server that serves this folder (it fetches `./hui_data.csv`; `file://` blocks the fetch).

## Data flow (bus transport, default)

```
 Plugin-MIDI ── …/midi/Device/Input/Dev{surface}/Channel{c}/… ──► BusGateway.on_publish (OUTGOING, note_on → note_on_<n>)
                                                                       └─► …/midi/Device/Output/Dev{rtp}/…      ──► Plugin-MIDI ──► rtpMIDI
 Plugin-MIDI ── …/midi/Device/Input/Dev{rtp}/Channel{c}/…     ──► BusGateway.on_publish (INCOMING, note_on → note_led_on_<n>)
                                                                       └─► …/midi/Device/Output/Dev{surface}/…  ──► Plugin-MIDI ──► surface
                         │ update_state() mutates the shared list-of-rows (under one lock)
                         ▼ every 0.5 s
     APK.audio/Gui/Display/MIDI_CSV_Writer/Device<n>/state  (retained JSON, on change)
     hui_data.csv ──► index.html fetch every 500 ms
```

`Dev{n}` is PLUGIN.MIDI's enumeration index and moves when ports come and go, so it is never configured: `PortDirectory` follows the retained `name` topics (an empty retained `name` is a port that left) and resolves each configured port **name** to its current index on every message. A message for a port with no known name, or to an output not currently present, is dropped, not guessed. Once the surface's output port is known, `initial_messages(state)` is replayed to it, so the surface wakes where it left off.

SysEx — the HUI LCD lines — crosses whole as hex `F0 … F7` on `…/Input/Dev{n}/SysEx` and `…/Output/Dev{n}/SysEx` (PLUGIN.MIDI a0e46ce); `scripts/test_bus_transport.py` checks the translation against PLUGIN.MIDI's `vectors/midi_wire.json`. This process opens no MIDI port; the old `mido` port transport was removed on 2026-10-30.

## The table

52 rows × 9 columns, defined once in `scripts/default/rows.json` (header, row names in order, the rows the page reads). Columns 0–7 are the eight channel strips; column 8 is the row name. Rows: a header, `lcd_line_0`/`lcd_line_1` (7-char LCD cells), `pitchwheel_0` (signed −8192…8191, mido's pitch), `note_on_0…15` (presses, notes 0–127 eight per row), `note_led_on_0…15` (LEDs the DAW lit), `control_change_0…15`. `scripts/test_rows_schema.py` checks the default table, every row the parser can name, and every row `index.html` reads against it.

`midiParser.get_row_name()` picks the row (`<type>_<number // 8>`), `get_column()` the column (`number % 8`). HUI LCD SysEx (header `00 00 66 05 00`) is written character by character by `main.update_state_lcd()`.

## The page

`index.html` draws eight strips: two LCD lines, REC/SOLO/MUTE/SEL lit from `note_led_on_0…3` (notes 0–31: REC 0–7, SOLO 8–15, MUTE 16–23, SEL 24–31), and a fader from `pitchwheel_0`; below them the raw table. It polls the CSV every 500 ms and turns its beacon red on a failed fetch. Where a broker is reachable (`/FrontEnd/shared/apk-bus.js`) it subscribes the retained `…/MIDI_CSV_Writer/+/state` instead and stops polling. A 🎛️ picker lists every surface heard there (labelled with its retained `Device<n>/name`); the page draws the picked one, and the pick is kept in `localStorage` (`midicsv.device`).

**Transport.** A bar above the strips: ⏪ REW 91, ⏩ FFWD 92, ⏹️ STOP 93, ▶️ PLAY 94, ⏺️ REC 95, 🔁 CYCLE 86 (Mackie layout). Each button is lit from `note_led_on_11` (columns 3–7) or `note_led_on_10` (column 6). With a bus, a click publishes `{note, velocity: 127}` and then `{note, velocity: 0}` 80 ms later to `…/MIDI_CSV_Writer/Device<n>/press` for the picked surface. The gateway subscribes `<STATE_TOPIC>/+/press` and `BusGateway.on_press()` treats each one as a surface press: OUTGOING, written to the `note_on` row, and forwarded to the device's `rtp_midi_write`. Bad JSON and unknown devices are swallowed. Without a bus the buttons are disabled.

**Identity badge.** The 🏷️ field in the header names the surface. It is kept in `localStorage` (`midicsv.device<n>.name`) and published retained on `…/MIDI_CSV_Writer/Device<n>/name` of the picked surface. Every page that is subscribed picks it up, and the browser tab's title follows it.

## Files

| File | Role |
|---|---|
| `scripts/main.py` | entry: `read_config()`, `load_devices()`, `initial_messages()`, `run_bus`, LCD SysEx into the table |
| `scripts/bus_transport.py` | topic ↔ `mido` translation (SysEx included), `PortDirectory`, `BusGateway`, the paho loop (`run`) |
| `scripts/midiParser.py` | message → `(row, column)` and value |
| `scripts/csvReader.py`, `csvWriter.py`, `Cell.py` | whole-table read/write; a cell coordinate |
| `scripts/test_midi_csv_writer.py`, `test_bus_transport.py`, `test_rows_schema.py` | pytest suites |
| `scripts/default/rows.json` | the row schema |
| `scripts/default/default_table.csv` | blank table; seeds a missing device table |
| `config.ini.example` | tracked defaults; `config.ini` (per machine) and `hui_data*.csv` (live state) are gitignored |
| `requirements.txt` | pinned Python dependencies |
| `index.html` | the surface view |
| `display.json` | OS launcher entry (`kind: web`, id `MIDI_CSV_Writer`); its `topic` is where the retained state is published |
