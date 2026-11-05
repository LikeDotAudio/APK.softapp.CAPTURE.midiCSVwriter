# CAPTURE.midiCSVwriter — HUI/MCU surface ↔ rtpMIDI pass-through, state kept in a CSV table
#
# Run as a script, a common mistake (mido or paho-mqtt not installed, no or a
# wrong config.ini, a state table that is not there) prints
# apkaudio_contracts.problems' problem_text with its fix and exits 1, not a
# traceback: cli_problems.install() is set before the imports that might fail (ROAD-3522).
if __name__ == "__main__":
    import cli_problems
    cli_problems.install()

import configparser
import os
import shutil
import time
from threading import Event, Thread

import csvReader
import csvWriter
import mido
import midiParser
from Cell import Cell
from midiParser import Direction

UPDATE_PERIOD = 0.5  # Seconds
stop_flag = Event()
SCRIPTS = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(SCRIPTS)
DEFAULT_TABLE = os.path.join(SCRIPTS, "default", "default_table.csv")
ROW_SCHEMA = os.path.join(SCRIPTS, "default", "rows.json")
# config.ini is per machine and untracked; config.ini.example is the tracked default.
CONFIG_FILES = (os.path.join(REPO, "config.ini"), os.path.join(REPO, "config.ini.example"))

UPDATE_LCD_CONSTANT = 0x66
LCD_POSITION_INDEX = 5
LCDS_PER_ROW = 8
SEGMENTS_PER_LCD = 7  # number of segments in each lcd section


def update_state(state: list[list[str]], message, direction: Direction) -> None:
    """Updates the state based on the midi message
    :param state: The state to update
    :param message: The midi message to parse
    :param direction: The direction of the midi message (incoming from or outgoing to rtp)
    """

    if message.type == "sysex":
        update_state_lcd(state, message, direction)
        return

    cell = midiParser.parse_message(message, direction, state)
    if cell is None:
        return

    state[cell.row][cell.column] = str(midiParser.get_message_value(message))


def update_state_lcd(state: list[list[str]], message, direction: Direction) -> None:
    """Updates the lcd portion of the state based on the midi message
    :param state: The state to update
    :param message: The midi message to parse
    :param direction: The direction of the midi message (incoming from or outgoing to rtp)
    """

    length = (len(message.data) - 1) - LCD_POSITION_INDEX
    starting_position = message.data[LCD_POSITION_INDEX]  # "id" of starting lcd segment

    position = starting_position

    for char_index in range(LCD_POSITION_INDEX + 1, LCD_POSITION_INDEX + length + 1):
        cell = lcd_segment_to_cell(state, position)
        if cell is None:
            position += 1
            continue

        new_char = chr(message.data[char_index])
        segment = position % SEGMENTS_PER_LCD

        cell_text = str(state[cell.row][cell.column])
        # ensure string length is at least SEGMENTS_PER_LCD
        if len(cell_text) < SEGMENTS_PER_LCD:
            cell_text = cell_text.ljust(SEGMENTS_PER_LCD, " ")

        cell_text = cell_text[:segment] + new_char + cell_text[segment + 1 :]
        state[cell.row][cell.column] = cell_text

        position += 1


def lcd_segment_to_cell(state: list[list[str]], position: int) -> Cell | None:
    """Returns the cell corresponding to the lcd segment
    :param state: The state containing the lcd text data
    :param position: The position of the lcd segment
    :return: The cell corresponding to the lcd segment
    """

    lcd_section = position // SEGMENTS_PER_LCD
    lcd_row_index = midiParser.get_row_index(
        "lcd_line_" + str(lcd_section // LCDS_PER_ROW), state
    )
    lcd_column_index = lcd_section % LCDS_PER_ROW

    if lcd_row_index is None:
        return None

    return Cell(lcd_row_index, lcd_column_index)


def initial_messages(state: list[list[str]]) -> list:
    """The messages that put the surface back where the table says it was:
    faders from `pitchwheel_0`, button LEDs from every `note_led_on_<n>` row
    (0..15 covers notes 0..127), knob LEDs from `control_change_6`.
    :param state: The state to read from
    :return: mido messages, in send order
    """
    messages = []
    fader_row_index = midiParser.get_row_index("pitchwheel_0", state)
    if fader_row_index is not None:
        fader_row = state[fader_row_index]
        for column in range(midiParser.ROW_SIZE):
            messages.append(mido.Message("pitchwheel", channel=column, pitch=int(fader_row[column])))

    for led in range(128 // midiParser.ROW_SIZE):
        led_row_index = midiParser.get_row_index("note_led_on_" + str(led), state)
        if led_row_index is not None:
            led_row = state[led_row_index]
            for column in range(midiParser.ROW_SIZE):
                messages.append(mido.Message("note_on", note=column + led * midiParser.ROW_SIZE,
                                             velocity=int(led_row[column])))

    knob_led_index = midiParser.get_row_index("control_change_6", state)
    if knob_led_index is not None:
        knob_led_row = state[knob_led_index]
        for column in range(midiParser.ROW_SIZE):
            messages.append(mido.Message("control_change", control=column + 6 * midiParser.ROW_SIZE,
                                         value=int(knob_led_row[column])))
    return messages


def resolve(path: str, base: str = REPO) -> str:
    """A config path, relative to the repo folder (never the working directory)."""
    return path if os.path.isabs(path) else os.path.join(base, path)


def read_config(path: str | None = None) -> tuple[configparser.ConfigParser, str]:
    """config.ini beside the repo, else the tracked config.ini.example."""
    config = configparser.ConfigParser()
    for candidate in ([path] if path else CONFIG_FILES):
        if candidate and os.path.exists(candidate):
            config.read(candidate)
            return config, candidate
    raise FileNotFoundError("no config: copy config.ini.example to config.ini")


def load_devices(config: configparser.ConfigParser, base: str = REPO) -> list[dict]:
    """Reads every configured device and its state table before any thread starts,
    so a bad entry fails the whole start instead of stranding the threads of the
    devices before it. A table that does not exist yet is seeded from DEFAULT_TABLE.
    Table paths are relative to `base` (the repo folder), not the working directory.
    :param config: The parsed config.ini
    :return: One dict per device: csv_path, state and the four port names
    """
    device_count = int(config.get("MIDI", "DEVICE_COUNT", fallback="0"))
    devices = []
    for n in range(device_count):
        csv_path = resolve(config.get("Paths", f"PATH_TO_CSV_FILE_{n}"), base)
        if not os.path.exists(csv_path):
            print(f"Device {n}: {csv_path} not found, seeding it from {DEFAULT_TABLE}")
            shutil.copyfile(DEFAULT_TABLE, csv_path)
        devices.append(
            {
                "csv_path": csv_path,
                "state": csvReader.read_state(csv_path),
                "midi_read": config.get("MIDI", f"MIDI_DEVICE_INPUT_PORT_{n}"),
                "midi_write": config.get("MIDI", f"MIDI_DEVICE_OUTPUT_PORT_{n}"),
                "rtp_midi_read": config.get("MIDI", f"RTPMIDI_INPUT_PORT_{n}"),
                "rtp_midi_write": config.get("MIDI", f"RTPMIDI_OUTPUT_PORT_{n}"),
            }
        )
    return devices


def run_bus(devices: list[dict], config: configparser.ConfigParser) -> list[Thread]:
    """The default transport: PLUGIN.MIDI owns the ports, this is the HUI
    translator on its topics (bus_transport.py)."""
    import bus_transport

    host = os.environ.get("MQTT_HOST") or config.get("Bus", "BROKER_HOST", fallback="localhost")
    port = int(os.environ.get("MQTT_PORT") or config.get("Bus", "BROKER_PORT", fallback="1883"))
    state_topic = config.get("Bus", "STATE_TOPIC", fallback=bus_transport.STATE_TOPIC_DEFAULT)

    def write_tables():
        for device in devices:
            csvWriter.write_state(device["csv_path"], device["state"])

    thread = Thread(target=bus_transport.run,
                    args=(devices, update_state, initial_messages, host, port, state_topic, stop_flag,
                          UPDATE_PERIOD, write_tables))
    thread.start()
    return [thread]


def parse_args(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description="HUI surface <-> rtpMIDI gateway, state in a CSV table")
    parser.add_argument("--config", help="config file (default: config.ini, else config.ini.example, beside the repo)")
    return parser.parse_args(argv)


def start(args):
    """The config, every device's table and the bus thread — or the mistake said plainly."""
    from cli_problems import fail
    try:
        config, config_path = read_config(args.config)
    except FileNotFoundError as error:
        fail("config_invalid", detail=args.config and f"--config {args.config}: no such file" or str(error),
             subject="config.ini", fix=["Copy config.ini.example to config.ini beside the repo (or pass --config FILE)."])
    print(f"config: {config_path}")
    try:
        devices = load_devices(config, os.path.dirname(os.path.abspath(config_path)))  # raises before any thread
        return run_bus(devices, config)   # PLUGIN.MIDI owns the ports; this only translates
    except (configparser.Error, ValueError) as error:
        fail("config_invalid", detail=f"{config_path}: {error}", subject=os.path.basename(config_path),
             fix=[f"Compare {os.path.basename(config_path)} with config.ini.example: every device n needs "
                  "PATH_TO_CSV_FILE_n and the four port names, and numbers must be numbers (MQTT_PORT too)."])


if __name__ == "__main__":
    args = parse_args()
    threads = start(args)

    try:
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("Keyboard interrupt received. Stopping threads...")
    finally:
        stop_flag.set()  # any exit from the main thread stops every device thread
        for thread in threads:
            thread.join()
