# CAPTURE.midiCSVwriter — HUI/MCU surface ↔ rtpMIDI pass-through, state kept in a CSV table — unit tests

import os
import sys
import tempfile
import pytest

# Ensure scripts directory is on sys.path
sys.path.insert(0, os.path.dirname(__file__))

from Cell import Cell
import csvReader
import csvWriter
import midiParser
from midiParser import Direction


class DummyMessage:
    def __init__(self, message_type: str, channel: int = 0, pitch: int = 0, control: int = 0, value: int = 0, note: int = 0, velocity: int = 0, data: tuple = ()):
        self.type = message_type
        self.channel = channel
        self.pitch = pitch
        self.control = control
        self.value = value
        self.note = note
        self.velocity = velocity
        self.data = data


def sample_state():
    return [
        ["one", "two", "three", "four", "five", "six", "seven", "eight", "track"],
        ["Group  ", "Chnnl  ", "Chnnl  ", "Chnnl  ", "Chnnl  ", "Chnnl  ", "Chnnl  ", "Chnnl  ", "lcd_line_0"],
        ["       ", "       ", "       ", "       ", "       ", "       ", "       ", "       ", "lcd_line_1"],
        ["1200", "3944", "3944", "3944", "3944", "434", "3944", "3944", "pitchwheel_0"],
        ["0", "0", "0", "0", "0", "0", "0", "0", "note_on_0"],
        ["0", "0", "0", "0", "0", "0", "0", "0", "note_led_on_0"],
    ]


def test_cell_equality():
    c1 = Cell(3, 4)
    c2 = Cell(3, 4)
    c3 = Cell(3, 5)
    assert c1 == c2
    assert c1 != c3
    assert repr(c1) == "Cell(row=3, column=4)"


def test_csv_read_write():
    state = sample_state()
    with tempfile.NamedTemporaryFile(mode="w+", delete=False, suffix=".csv") as tmp:
        temporary_path = tmp.name

    try:
        csvWriter.write_state(temporary_path, state)
        read_back = csvReader.read_state(temporary_path)
        assert read_back == state

        value = csvReader.read(temporary_path, Cell(3, 0))
        assert value == 1200
    finally:
        if os.path.exists(temporary_path):
            os.remove(temporary_path)


def test_midi_parser_row_index():
    state = sample_state()
    assert midiParser.get_row_index("pitchwheel_0", state) == 3
    assert midiParser.get_row_index("lcd_line_0", state) == 1
    assert midiParser.get_row_index("nonexistent", state) is None


def test_midi_parser_pitchwheel():
    state = sample_state()
    message = DummyMessage("pitchwheel", channel=0, pitch=4096)
    cell = midiParser.parse_message(message, Direction.INCOMING, state)
    assert cell == Cell(3, 0)
    assert midiParser.get_message_value(message) == 4096


def test_midi_parser_note_on():
    state = sample_state()
    message_out = DummyMessage("note_on", note=2, velocity=127)
    cell_out = midiParser.parse_message(message_out, Direction.OUTGOING, state)
    assert cell_out == Cell(4, 2)

    message_in = DummyMessage("note_on", note=2, velocity=127)
    cell_in = midiParser.parse_message(message_in, Direction.INCOMING, state)
    assert cell_in == Cell(5, 2)


def test_midi_parser_bytes_to_int():
    data = (0x01, 0x02)
    assert midiParser.bytes_to_int(data) == (1 << 8) + 2


def test_midi_parser_sysex_lcd_lines():
    sysex_line0 = DummyMessage("sysex", data=(0x00, 0x00, 0x66, 0x05, 0x00, 0x10, 0x41, 0x42, 0x43))
    sysex_line1 = DummyMessage("sysex", data=(0x00, 0x00, 0x66, 0x05, 0x00, 0x40, 0x44, 0x45, 0x46))
    assert midiParser.get_row_name(sysex_line0, Direction.INCOMING) == "lcd_line_0"
    assert midiParser.get_row_name(sysex_line1, Direction.INCOMING) == "lcd_line_1"


def test_load_devices_seeds_missing_table_before_any_thread():
    import configparser
    import main

    with tempfile.TemporaryDirectory() as tmp:
        missing = os.path.join(tmp, "device_1.csv")
        config = configparser.ConfigParser()
        config.read_dict(
            {
                "Paths": {"PATH_TO_CSV_FILE_0": missing},
                "MIDI": {
                    "DEVICE_COUNT": "1",
                    "MIDI_DEVICE_INPUT_PORT_0": "in",
                    "MIDI_DEVICE_OUTPUT_PORT_0": "out",
                    "RTPMIDI_INPUT_PORT_0": "rtp in",
                    "RTPMIDI_OUTPUT_PORT_0": "rtp out",
                },
            }
        )
        devices = main.load_devices(config)
        assert os.path.exists(missing)
        assert midiParser.get_row_index("note_led_on_15", devices[0]["state"]) is not None


def test_load_devices_fails_whole_start_on_missing_key():
    import configparser
    import main

    config = configparser.ConfigParser()
    config.read_dict({"Paths": {}, "MIDI": {"DEVICE_COUNT": "1"}})
    with pytest.raises(configparser.NoOptionError):
        main.load_devices(config)
