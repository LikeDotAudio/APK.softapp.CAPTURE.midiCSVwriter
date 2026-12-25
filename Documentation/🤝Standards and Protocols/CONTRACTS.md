# CAPTURE.midiCSVwriter contracts

## MQTT (topics come from `apkaudio_contracts.families`)

| Direction | Topic | Payload | Retained | Kept at |
|---|---|---|---|---|
| subscribe | `APK.audio/System/Protocols/midi/Device/Input/#` | per event | | `scripts/bus_transport.py:212` |
| subscribe | `…/midi/Device/Output/+/name` | port name (empty = gone) | by PLUGIN.MIDI | `:158`, `:212` |
| subscribe | `<STATE_TOPIC>/+/press` | `{"note":n,"velocity":v[,"channel":c]}` | | `:218` |
| publish | `…/Device/Output/Dev{m}/Channel{c}/Note/{n}`, `ControlChange/{cc}`, `PitchBend` (0..16383), `ProgramChange` | number | no | `:139` |
| publish | `…/Output/Dev{m}/SysEx` | hex `F0 … F7` | no | `:90`, `:139` |
| publish | `<STATE_TOPIC>/Device{n}/state` | `{"device","surface","rows":{name:[8]}}`, on change | yes | `:286`, `:293` |
| page publish | `…/MIDI_CSV_Writer/Device<n>/press`, `…/Device<n>/name` | press JSON; name text (retained) | name yes | `index.html:560`, `:581` |

`STATE_TOPIC` defaults to `APK.audio/Gui/Display/MIDI_CSV_Writer` (`:79`). Channels are 1-based on the bus. `Dev{n}` is an enumeration index; ports are found by name. The broker login comes from `broker_auth` (`APK_MQTT_USERNAME`, `APK_MQTT_PASSWORD`).

## Command line

`python3 scripts/main.py [--config FILE]` (`scripts/main.py:202`). A common mistake prints a problem-catalogue text and exits 1 (`scripts/cli_problems.py`); `APK_DEBUG=1` keeps the traceback; Ctrl+C exits.

## Configuration (`config.ini`, else `config.ini.example`; `scripts/main.py:144`)

`[Bus] BROKER_HOST, BROKER_PORT, STATE_TOPIC`; `[Paths] PATH_TO_CSV_FILE_<n>`; `[MIDI] DEVICE_COUNT, MIDI_DEVICE_INPUT_PORT_<n>, MIDI_DEVICE_OUTPUT_PORT_<n>, RTPMIDI_INPUT_PORT_<n>, RTPMIDI_OUTPUT_PORT_<n>`. Environment `MQTT_HOST` and `MQTT_PORT` win (`scripts/main.py:187`). Relative paths resolve against the repository folder.

## State table (CSV)

Eight value columns plus a row name in column 9. Schema: `scripts/default/rows.json`; blank seed: `scripts/default/default_table.csv`. Rows: `lcd_line_0/1` (7-character cells), `pitchwheel_0` (signed -8192..8191), `note_on_0..15`, `note_led_on_0..15`, `control_change_0..15`. HUI display SysEx header `00 00 66 05 00` (`scripts/midiParser.py:7`).

## Page

Polls `./hui_data.csv` every 500 ms (`index.html:541`); with a bus it subscribes `…/+/state` and stops. `localStorage`: `midicsv.device`, `midicsv.device<n>.name`. Transport notes 86, 91-95 (`index.html:302-307`).

## Manifest

`display.json`: id `MIDI_CSV_Writer`, `app: index.html`, `topic` as above.

## Tests

`python3 -m pytest -q scripts` (29 tests; no broker and no hardware) and `npm test` for the page table.
