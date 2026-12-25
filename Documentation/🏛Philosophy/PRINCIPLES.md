# Principles — CAPTURE.midiCSVwriter

What this app keeps, each pointed at the code that keeps it. Ecosystem rules live in the APK.audio root's `Documentation/🏛Philosophy/` (cited by path, not copied).

| Principle | Kept by |
|---|---|
| **The table is the interface.** State has one shape — a CSV whose 9th column names the row — and every reader finds a row by name, never by position. | `scripts/midiParser.py:38` `get_row_index()`; `scripts/main.py:108` `initial_messages()`; `index.html:421` `renderMatrix()` (label = last column) |
| **Pass-through first, observe second.** Every message is forwarded unchanged; the state update is a side effect, so the surface and the DAW keep talking when a message maps to no cell. | `scripts/bus_transport.py` `BusGateway.on_publish()` |
| **One owner per port; identity is the port name.** PLUGIN.MIDI holds the ALSA ports and this gateway is a translator on its topics. A port is found by its name in PLUGIN.MIDI's retained `Dev{n}/name`, never by its index; an unknown port is dropped, not guessed. | `scripts/bus_transport.py` `PortDirectory`, `BusGateway.send()`; tested in `scripts/test_bus_transport.py` |
| **The schema is written once.** The row names live in `scripts/default/rows.json`; the default table, the parser and the page are tested against it. | `scripts/test_rows_schema.py` |
| **The surface wakes where it left off.** On start the stored faders, every `note_led_on_<n>` LED row (0–15) and the `control_change_6` knob ring are written back to the hardware. | `scripts/main.py:108` `initial_messages()` |
| **Fail the whole start, not half of it.** Every device's config and table is read before any thread starts; a missing table is seeded from the blank default; any exit from the main thread sets `stop_flag`. | `scripts/main.py:154` `load_devices()` (seeds a missing table), and `finally: stop_flag.set()` |
| **The page presses like the surface, and writes nothing else to MIDI.** (Since 2026-11-04.) The transport bar ⏪ ⏩ ⏹️ ▶️ ⏺️ 🔁 sends only a momentary press and release, the same notes the hardware sends (Mackie layout 91–95 and 86). They go to `Device<n>/press`, and the gateway turns them into a surface press (`Direction.OUTGOING`), so they land in the `note_on` rows like any hardware press. That is the record. No setting is changed and no hardware is configured, so Root `Documentation/🏛Philosophy/Doctrine/readme.A frame may not write to hardware.md` (which governs configuration writes with a diff, a warning and a push log) is not crossed. **Owner ruling, 2026-11-05: a momentary press from a page is not a write to hardware** (root ROAD-3513, closed). With no bus the buttons are disabled, so a CSV-only page stays read-only. | `index.html` `.tp-btn` click handler; `scripts/bus_transport.py` `BusGateway.on_press()`; `scripts/test_bus_transport.py` `test_page_press_goes_to_rtp_like_a_surface_press` |
| **The device names itself once, for every viewer.** The 🏷️ badge keeps the name in the browser and retained on `Device<n>/name`, so every page showing the surface shows the same name. The name is a label: identity stays the port name. | `index.html` `saveName()` |
| **Say when it is stale.** A failed fetch turns the beacon red and replaces the timestamp with "Offline / Error loading CSV". | `index.html:409–412` |
| **Draw the wire value honestly.** The fader is drawn from mido's signed pitchwheel (−8192…8191, centre 0); the strip buttons and the transport light from the LED state the DAW sent back, not from presses. | `index.html:463`, `index.html:433` `BUTTONS` |
| **An unknown port is dropped, not guessed.** A message for a port with no known name goes nowhere. | `scripts/bus_transport.py` `BusGateway.on_publish()`, `send()` |
| **Configuration in `config.ini`, wire constants in code.** Port names, transport, broker and table paths are in `config.ini` (per machine, untracked; tracked defaults in `config.ini.example`); paths resolve against the repo, never the cwd; the code holds only protocol constants. Root: `no hard-coded discovery lists`. | `config.ini.example`, `main.resolve()`; `scripts/midiParser.py:6–8`, `scripts/main.py` `UPDATE_LCD_CONSTANT` (`scripts/main.py:33`) etc. |

## Where the code falls short

- Without a bus the page reads only `./hui_data.csv`; device 1's table (`hui_data_1.csv`) is reachable only through the bus picker.
- The transport note numbers are the Mackie layout, typed into `index.html` (`data-note`). That matches the strips' REC/SOLO/MUTE/SEL layout, but a true-HUI DAW (zone/port transport) is not served.
