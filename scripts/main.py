# CAPTURE.midiCSVwriter — HUI/MCU surface ↔ rtpMIDI pass-through, state kept in a CSV table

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
POLL_PERIOD = 0.01  # Seconds
stop_flag = Event()
DEFAULT_TABLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "default", "default_table.csv")

UPDATE_LCD_CONSTANT = 0x66
LCD_POSITION_INDEX = 5
LCDS_PER_ROW = 8
SEGMENTS_PER_LCD = 7  # number of segments in each lcd section


def handle_midi_input(
    input_port_name: str,
    output_port_name: str,
    state: list[list[str]],
    direction: Direction,
) -> None:
    """Handles input from the device and updates the shared state accordingly
    :param input_port_name: The name of the midi input port to read from
    :param output_port_name: The name of the midi output port to write to
    :param state: The state to update
    :param direction: The direction of the midi message (incoming from or outgoing to rtp)
    """

    try:
        output_port = mido.open_output(output_port_name)
        input_port = mido.open_input(input_port_name)
    except Exception as e:
        print(f"Could not open output port {output_port_name}: {e}")
        return

    try:
        listen_to_midi(input_port, output_port, state, direction)
    except Exception as e:
        print(f"Error in listen_to_midi: {e}")

    print(f"Closing port {input_port_name}")
    input_port.close()
    print(f"Closing port {output_port_name}")
    output_port.close()


def listen_to_midi(input_port, output_port, state: list[list[str]], direction: Direction) -> None:
    while True:
        if stop_flag.is_set():
            print("Stopping thread")
            break

        for message in input_port.iter_pending():
            if message.type == "sysex" and direction == Direction.INCOMING:
                print(message)
                print(message.hex())
            update_state(state, message, direction)
            output_port.send(message)

        time.sleep(POLL_PERIOD)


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


def init_device_from_state(state: list[list[str]], output_port_name: str) -> None:
    """Sets all faders and LEDs to the values in the state
    :param state: The state to read from
    :param output_port_name: The name of the output port to write to
    """

    try:
        output_port = mido.open_output(output_port_name)
    except Exception as e:
        print(f"Could not open output port {output_port_name}: {e}")
        return

    # faders
    fader_row_index = midiParser.get_row_index("pitchwheel_0", state)
    if fader_row_index is not None:
        fader_row = state[fader_row_index]
        for column in range(midiParser.ROW_SIZE):
            value = int(fader_row[column])
            message = mido.Message("pitchwheel")
            message.channel = column
            message.pitch = value
            output_port.send(message)

    # button leds — every note_led_on_<n> row the table holds (0..15 covers notes 0..127)
    for led in range(128 // midiParser.ROW_SIZE):
        led_row_index = midiParser.get_row_index("note_led_on_" + str(led), state)
        if led_row_index is not None:
            led_row = state[led_row_index]
            for column in range(midiParser.ROW_SIZE):
                value = int(led_row[column])
                message = mido.Message("note_on")
                message.note = column + led * midiParser.ROW_SIZE
                message.velocity = value
                output_port.send(message)

    # knob leds
    knob_led_index = midiParser.get_row_index("control_change_6", state)
    if knob_led_index is not None:
        knob_led_row = state[knob_led_index]
        for column in range(midiParser.ROW_SIZE):
            value = int(knob_led_row[column])
            message = mido.Message("control_change")
            message.control = column + 6 * midiParser.ROW_SIZE
            message.value = value
            output_port.send(message)

    output_port.close()


def update_csv(csv_path: str, state: list[list[str]], period: float) -> None:
    """Updates the csv file periodically
    :param csv_path: The path to the csv file
    :param state: The state to write to the csv file
    :param period: Update interval in seconds
    """

    while not stop_flag.is_set():
        csvWriter.write_state(csv_path, state)
        time.sleep(period)


def load_devices(config: configparser.ConfigParser) -> list[dict]:
    """Reads every configured device and its state table before any thread starts,
    so a bad entry fails the whole start instead of stranding the threads of the
    devices before it. A table that does not exist yet is seeded from DEFAULT_TABLE.
    :param config: The parsed config.ini
    :return: One dict per device: csv_path, state and the four port names
    """
    device_count = int(config.get("MIDI", "DEVICE_COUNT", fallback="0"))
    devices = []
    for n in range(device_count):
        csv_path = config.get("Paths", f"PATH_TO_CSV_FILE_{n}")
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


if __name__ == "__main__":
    config = configparser.ConfigParser()
    config.read("config.ini")

    devices = load_devices(config)  # raises here, before any thread exists
    threads = []

    for device in devices:
        csv_path, state = device["csv_path"], device["state"]
        midi_read, midi_write = device["midi_read"], device["midi_write"]
        rtp_midi_read, rtp_midi_write = device["rtp_midi_read"], device["rtp_midi_write"]

        init_device_from_state(state, midi_write)

        hui_input_thread = Thread(
            target=handle_midi_input,
            args=(midi_read, rtp_midi_write, state, Direction.OUTGOING),
        )
        rtp_input_thread = Thread(
            target=handle_midi_input,
            args=(rtp_midi_read, midi_write, state, Direction.INCOMING),
        )
        csv_writer = Thread(
            target=update_csv, args=(csv_path, state, UPDATE_PERIOD)
        )

        hui_input_thread.start()
        rtp_input_thread.start()
        csv_writer.start()

        threads.extend([hui_input_thread, rtp_input_thread, csv_writer])

    try:
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("Keyboard interrupt received. Stopping threads...")
    finally:
        stop_flag.set()  # any exit from the main thread stops every device thread
        for thread in threads:
            thread.join()
