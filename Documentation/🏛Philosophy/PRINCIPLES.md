# Principles — CAPTURE.midiCSVwriter

What this app keeps, each pointed at the code that keeps it. Ecosystem rules live in the APK.audio root's `Documentation/🏛Philosophy/` (cited by path, not copied).

| Principle | Kept by |
|---|---|
| **The table is the interface.** State has one shape — a CSV whose 9th column names the row — and every reader finds a row by name, never by position. | `scripts/midiParser.py:38` `get_row_index()`; `scripts/main.py:143` `init_device_from_state()`; `index.html:346` `renderMatrix()` (label = last column) |
| **Pass-through first, observe second.** Every message is forwarded unchanged; the state update is a side effect, so the surface and the DAW keep talking when a message maps to no cell. | `scripts/bus_transport.py` `BusGateway.on_publish()`; `scripts/main.py` `listen_to_midi()` (mido transport) |
| **One owner per port; identity is the port name.** PLUGIN.MIDI holds the ALSA ports and this gateway is a translator on its topics. A port is found by its name in PLUGIN.MIDI's retained `Dev{n}/name`, never by its index; an unknown port is dropped, not guessed. | `scripts/bus_transport.py` `PortDirectory`, `BusGateway.send()`; tested in `scripts/test_bus_transport.py` |
| **The schema is written once.** The row names live in `scripts/default/rows.json`; the default table, the parser and the page are tested against it. | `scripts/test_rows_schema.py` |
| **The surface wakes where it left off.** On start the stored faders, every `note_led_on_<n>` LED row (0–15) and the `control_change_6` knob ring are written back to the hardware. | `scripts/main.py:143–189` |
| **Fail the whole start, not half of it.** Every device's config and table is read before any thread starts; a missing table is seeded from the blank default; any exit from the main thread sets `stop_flag`. | `scripts/main.py:204` `load_devices()`, line 217 seeding, line 269 `finally: stop_flag.set()` |
| **A frame reads, it does not write.** The page only fetches and draws; it sends nothing to MIDI. Root: `Documentation/🏛Philosophy/Doctrine/readme.A frame may not write to hardware.md`. | `index.html:331` `fetchCSV()` is the only I/O |
| **Say when it is stale.** A failed fetch turns the beacon red and replaces the timestamp with "Offline / Error loading CSV". | `index.html:340–343` |
| **Draw the wire value honestly.** The fader is drawn from mido's signed pitchwheel (−8192…8191, centre 0); the strip buttons light from the LED state the DAW sent back, not from presses. | `index.html:385`, `index.html:368` `BUTTONS` |
| **Keep going on a bad port.** A port that will not open is printed and that thread ends; the other threads carry on. | `scripts/main.py:27` `handle_midi_input()` |
| **Configuration in `config.ini`, wire constants in code.** Port names, transport, broker and table paths are in `config.ini` (per machine, untracked; tracked defaults in `config.ini.example`); paths resolve against the repo, never the cwd; the code holds only protocol constants. Root: `no hard-coded discovery lists`. | `config.ini.example`, `main.resolve()`; `scripts/midiParser.py:6–8`, `scripts/main.py` `UPDATE_LCD_CONSTANT` etc. |

## Where the code falls short

- The page reads only `./hui_data.csv`; device 1's table (`hui_data_1.csv`) has no view. Subscribing the page to the retained bus state waits on the shared browser bus helper (WEB.Frontend-Assets).
- HUI LCD SysEx does not cross the bus until PLUGIN.MIDI carries SysEx; until then `--transport mido` is the fallback, and it cannot share the ports with Plugin-MIDI.
- The mido transport's CSV writer rewrites the whole table every 0.5 s whether or not anything changed (`update_csv()`); the bus transport publishes its retained state on change only.
