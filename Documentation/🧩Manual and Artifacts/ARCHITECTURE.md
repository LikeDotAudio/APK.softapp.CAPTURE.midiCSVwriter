# Architecture — CAPTURE.midiCSVwriter

Two halves that share one file: a Python gateway that writes `hui_data.csv`, and a static page that reads it.

## Use it

```bash
cd PODS/POD.THIN/Softapps/CAPTURE/CAPTURE.midiCSVwriter   # config.ini and the CSV paths are relative to here
pip install --user mido python-rtmidi
python3 scripts/main.py                                   # Ctrl+C stops every thread
python3 -m pytest -q scripts/test_midi_csv_writer.py      # 9 tests
```

Edit `config.ini` first: `[MIDI] DEVICE_COUNT`, and per device `n` the four port names exactly as `mido.get_input_names()` / `get_output_names()` print them, plus `[Paths] PATH_TO_CSV_FILE_<n>`. A table that does not exist is created from `scripts/default/default_table.csv` on first run.

Open `index.html` from a server that serves this folder (it fetches `./hui_data.csv`; `file://` blocks the fetch).

## Data flow

```
 surface in ──► listen_to_midi(OUTGOING) ──► rtpMIDI out        (note_on → note_on_<n>)
 surface out ◄── listen_to_midi(INCOMING) ◄── rtpMIDI in        (note_on → note_led_on_<n>, sysex → lcd_line_0/1)
                         │ update_state() mutates the shared list-of-rows
                         ▼
                update_csv() every 0.5 s ──► hui_data.csv ──► index.html fetch every 500 ms
```

Per device, `scripts/main.py` runs three non-daemon threads over one shared `state` (a list of string rows): two `handle_midi_input()` directions and one `update_csv()`. Before they start, `init_device_from_state()` replays the stored faders, LED rows and knob ring to the surface.

## The table

52 rows × 9 columns. Columns 0–7 are the eight channel strips; column 8 is the row name. Rows: a header, `lcd_line_0`/`lcd_line_1` (7-char LCD cells), `pitchwheel_0` (signed −8192…8191), `note_on_0…15` (presses, notes 0–127 eight per row), `note_led_on_0…15` (LEDs the DAW lit), `control_change_0…15`.

`midiParser.get_row_name()` picks the row (`<type>_<number // 8>`), `get_column()` the column (`number % 8`). HUI LCD SysEx (header `00 00 66 05 00`) is written character by character by `main.update_state_lcd()`.

## The page

`index.html` draws eight strips: two LCD lines, REC/SOLO/MUTE/SEL lit from `note_led_on_0…3` (notes 0–31: REC 0–7, SOLO 8–15, MUTE 16–23, SEL 24–31), and a fader from `pitchwheel_0`; below them the raw table. It polls every 500 ms and turns its beacon red on a failed fetch.

## Files

| File | Role |
|---|---|
| `scripts/main.py` | gateway entry: `load_devices()`, threads, LCD SysEx, state replay |
| `scripts/midiParser.py` | message → `(row, column)` and value |
| `scripts/csvReader.py`, `csvWriter.py`, `Cell.py` | whole-table read/write; a cell coordinate |
| `scripts/test_midi_csv_writer.py` | pytest suite |
| `scripts/default/default_table.csv` | blank table; seeds a missing device table |
| `hui_data.csv` | device 0's live table (committed with sample values) |
| `config.ini` | devices, ports, table paths |
| `index.html` | the surface view |
| `display.json` | OS launcher entry (`kind: web`, id `MIDI_CSV_Writer`) |
