# MIDI HUI CSV Surface manual

## Purpose

A gateway translates a HUI (Human User Interface) control surface to an rtpMIDI session. A web page shows the eight channel strips of the surface.

## Before you start

- You need Python 3.
- `PLUGIN.MIDI` must run. It owns the MIDI ports.
- You need an MQTT broker.
- You need the port names that `PLUGIN.MIDI` publishes.

## Install and start

1. Run `pip install --user -r requirements.txt`.
2. Copy `config.ini.example` to `config.ini`.
3. Set the four port names of each device in `config.ini`.

WARNING: At the start, the gateway writes the stored fader positions and LEDs to the surface. Motor faders can move.

4. Keep your hands off the faders.
5. Run `python3 scripts/main.py`.

To stop the gateway, press Ctrl+C.

## Operate

1. Serve the repository folder over HTTP.
2. Open `index.html`.
3. Choose the surface in the picker.
4. Type a name for the surface in the name field.
5. Read the faders, the LEDs and the two display lines.

WARNING: The transport buttons send a press to the DAW (Digital Audio Workstation). **REC** can start a recording.

6. Click a transport button only if you want the DAW to act.

The transport buttons work only with a bus connection.

## Screen

The beacon is green when the data arrives. Each channel strip has two display lines, four buttons and a fader.

![Surface page with eight channel strips and an empty state](../📸Shots/surface.png)

The picture shows the real page with the blank default table. In this version, the state table below the strips does not show. A shared style rule hides it.

## Troubleshooting

| Problem | Cause | Action |
|---|---|---|
| Beacon red, "Offline" | No `hui_data.csv` beside the page. | Start the gateway in the same folder. |
| The surface does not react | A port name is wrong. | Compare `config.ini` with the names on the bus. |
| `config_invalid` message | A key is missing or not a number. | Compare with `config.ini.example`. |
| A Python module is not installed | A dependency is missing. | Run the `pip install` command. |
| Transport buttons are grey | No bus. | Open the page where a broker is reachable. |

## Limits

- The page reads `hui_data.csv` for device 0 only. Other devices need the bus.
- The transport notes follow the Mackie layout.
- The gateway drops a message to a port that is not present.
