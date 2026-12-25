# CAPTURE.midiCSVwriter contracts

## MQTT (topics come from `apkaudio_contracts.families`, `scripts/bus_transport.py:77-81`)

| Direction | Topic | Payload | Retained | Kept at |
|---|---|---|---|---|
| subscribe | `APK.audio/System/Protocols/midi/Device/Input/#` | one value per event | | `scripts/bus_transport.py:212-213` |
| subscribe | `…/midi/Device/Output/+/name` | port name (empty = port gone), from PLUGIN.MIDI | yes (publisher) | `:164`, `:213` |
| subscribe | `<STATE_TOPIC>/+/press` | `{"note":n,"velocity":v,"channel":c}`; velocity default 127, channel default 0 (0-based) | | `:215`, `:218-242` |
| publish | `…/Device/Output/Dev{m}/Channel{c}/Note/{n}`, `ControlChange/{cc}`, `PitchBend` (0..16383), `ProgramChange` | decimal number; a note-off is `0` | no, QoS 0 | `:139-155`, `:325` |
| publish | `…/Device/Output/Dev{m}/SysEx` | hex `F0 … F7`, upper case, spaces | no | `:102`, `:143` |
| publish | `<STATE_TOPIC>/Device{n}/state` | `{"device":n,"surface":"<input port name>","rows":{name:[8 strings]}}`, keys sorted, on change only | yes | `:286-304` |
| page subscribe | `…/Gui/Display/MIDI_CSV_Writer/+/state`, `+/name` | as above; a name is plain text | | `index.html:628`, `:639` |
| page publish | `…/MIDI_CSV_Writer/Device<n>/press` | `{note,velocity:127}`, then velocity 0 after 80 ms | no | `index.html:560-561` |
| page publish | `…/MIDI_CSV_Writer/Device<n>/name` | name text, at most 40 characters | yes | `index.html:286`, `:581` |

Input topics that the gateway translates: `Dev{n}/Channel{c}/{Note|ControlChange}/{number}`, `Dev{n}/Channel{c}/{PitchBend|ProgramChange}` and `Dev{n}/SysEx`; all others are dropped (`bus_transport.py:83-136`). A SysEx payload must be even-length hex, start `F0`, end `F7`, and hold only 7-bit data (`:90-99`). Channels are 1-based on the bus. `Dev{n}` is an enumeration index; ports are matched by name (`:158-185`, `:254-266`).

Routing: the surface input port goes to the rtpMIDI output (`note_on_<n>` rows); the rtpMIDI input port goes to the surface output (`note_led_on_<n>` rows) (`bus_transport.py:257-266`). The gateway replays the stored faders and LEDs once, when the surface output port is first known (`:343-346`).

`STATE_TOPIC` defaults to `APK.audio/Gui/Display/MIDI_CSV_Writer` (`bus_transport.py:79`). MQTT client id `capture-midicsvwriter`, reconnect delay 1-30 s (`:315`, `:324`); the page uses `midicsv-<random hex>` (`index.html:624`). The broker login comes from `broker_auth` (`APK_MQTT_USERNAME`, `APK_MQTT_PASSWORD`; only one set = anonymous) (`bus_transport.py:73`, `:314`).

## Surface protocol (HUI)

- Channel strip = column 0-7. Row = `note // 8` or `control // 8`; column = `note % 8` or `control % 8`; pitch wheel row = `channel // 8`, column = `channel % 8` (`scripts/midiParser.py:80-120`).
- Page button rows: REC `note_led_on_0`, SOLO `_1`, MUTE `_2`, SEL `_3` (`index.html:431-433`). Transport notes: 86 cycle, 91 rewind, 92 fast forward, 93 stop, 94 play, 95 record (`index.html:301-307`).
- LCD SysEx: header `00 00 66 05 00`, then a position byte, then ASCII. Position `0x00-0x37` = `lcd_line_0`, `0x38-0x6F` = `lcd_line_1`; 7 characters per cell, 8 cells per line (`midiParser.py:7-8`, `:112-118`; `scripts/main.py:33-105`). The DAW's SysEx is forwarded whole to the surface.
- Replay set: 8 pitch wheels, 128 note LEDs, control changes 48-55 (row `control_change_6`) (`main.py:108-136`).

## Command line

`python3 scripts/main.py [--config FILE]` (`scripts/main.py:202-206`). Ctrl+C stops the threads. A common mistake prints a problem-catalogue text and exits 1; `cli_problems` codes are `config_invalid`, `bad_json`, `bad_input`, `timeout`, `fetch_failed`, `file_unreadable`, `script_error` (`scripts/cli_problems.py:100-155`); `guarded()` returns 130 on Ctrl+C. `APK_DEBUG=1` keeps the traceback (`:138`, `:153`). Passwords in URLs are redacted (`:66-68`).

## Configuration (`config.ini`, else `config.ini.example`; `scripts/main.py:31`, `:144-151`)

| Section | Key | Default | Kept at |
|---|---|---|---|
| `[Bus]` | `BROKER_HOST`, `BROKER_PORT`, `STATE_TOPIC` | `localhost`, `1883`, see above | `main.py:187-189` |
| `[Paths]` | `PATH_TO_CSV_FILE_<n>` | required | `main.py:165` |
| `[MIDI]` | `DEVICE_COUNT`; `MIDI_DEVICE_INPUT_PORT_<n>`, `MIDI_DEVICE_OUTPUT_PORT_<n>`, `RTPMIDI_INPUT_PORT_<n>`, `RTPMIDI_OUTPUT_PORT_<n>` | count 0; names required | `main.py:162`, `:173-176` |

Environment `MQTT_HOST` and `MQTT_PORT` win (`main.py:187-188`). A relative table path resolves against the folder of the config file (`main.py:139-141`, `:219`). `config.ini` and `hui_data*.csv` are git-ignored.

## State table (CSV)

Nine columns: eight values and the row name. 52 rows: `lcd_line_0/1`, `pitchwheel_0` (signed -8192..8191), `note_on_0..15` and `note_led_on_0..15` (interleaved), `control_change_0..15`. Schema: `scripts/default/rows.json` (`header`, `rows`, `page_rows`); blank seed: `scripts/default/default_table.csv`. A missing table is seeded from it (`main.py:166-168`). The gateway rewrites every table every 0.5 s (`main.py:24`, `:191-197`).

## Page

- Polls `./hui_data.csv` (cache-busted) every 500 ms; the first bus state stops the poll (`index.html:329`, `:541`, `:607-608`).
- Loads `/FrontEnd/shared/apk-bus.js` (`window.APKBus.connect`) and the vendored `apk-contracts`, `apk-table` and `apk-softapp` (`index.html:322-327`, `:624`).
- `APKSoftapp.describe()`: inputs `Surface state (bus)`, `hui_data.csv`; outputs `Channel strips`, `State table`; controls `Refresh Now`, `Transport`, `Device name`, `Surface`; problems `http_not_found`, `fetch_failed`, `bad_input`, `bad_json` (`index.html:519-537`). It also calls `inheritTheme()` (`:518`).
- `localStorage`: `midicsv.device` (picked surface), `midicsv.device<n>.name` (`index.html:508`, `:569`).
- Table id `midi-csv-state`, read-only, reachable with `APKTable.get()`; page global `csvStateTable(host)` returns `{show(matrix)}` (`js/csv-table.js:8-31`).

## Python API

`Cell(row, column)` (`scripts/Cell.py:3`); `csvReader.read(path, cell)`, `read_state(path)` (`scripts/csvReader.py:7`, `:24`); `csvWriter.write_state(path, state)` (`scripts/csvWriter.py:7`); `midiParser.parse_message`, `get_row_index`, `get_message_value`, `Direction` (`scripts/midiParser.py`); `bus_transport.parse_sysex`, `sysex_hex`, `topic_to_message`, `message_to_topic`, `PortDirectory`, `BusGateway`, `connect`, `run` (`scripts/bus_transport.py`).

## Manifest and packaging

`display.json`: id `MIDI_CSV_Writer`, `kind: web`, `class: execution`, group `Ingest & Capture`, `autostart: false`, `app: APK:Softapps/CAPTURE/CAPTURE.midiCSVwriter/index.html`, `topic` as above. `requirements.txt`: `paho-mqtt==2.1.0`, `mido==1.3.3`, `pytest==9.0.2`.

## Tests

`python3 -m pytest -q scripts` (29 test functions; no broker and no hardware; the PLUGIN.MIDI vector test skips without that checkout) and `npm test` (`tests/table.test.mjs`). `npm test` reads `hui_data.csv`, which is git-ignored, so it needs a local copy (`tests/table.test.mjs:16`).

## Audit coverage

Read line by line: `.gitignore`, `config.ini.example`, `display.json`, `package.json`, `requirements.txt`, `index.html`, `js/csv-table.js`, `scripts/Cell.py`, `bus_transport.py`, `cli_problems.py`, `csvReader.py`, `csvWriter.py`, `main.py`, `midiParser.py`, `test_bus_transport.py`, `test_midi_csv_writer.py`, `test_rows_schema.py`, `scripts/default/default_table.csv` (all rows), `rows.json`, `tests/table.test.mjs`, `tests/apk-table-shim.cjs`.

Not read: `vendor/` (third-party and vendored copies), `README.md` and other documentation pages.
