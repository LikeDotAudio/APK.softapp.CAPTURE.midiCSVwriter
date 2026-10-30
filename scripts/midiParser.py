# CAPTURE.midiCSVwriter — HUI/MCU surface ↔ rtpMIDI pass-through, state kept in a CSV table

from enum import Enum
from Cell import Cell

ROW_SIZE = 8
HUI_SYSEX_HEADER = (0x00, 0x00, 0x66, 0x05, 0x00)
LCD_POSITION_INDEX = 5


class Direction(Enum):
    INCOMING = 1
    OUTGOING = 0


def parse_message(message, direction: Direction, state: list[list[str]]) -> Cell | None:
    """Parses the midi message and returns the corresponding cell in the state
    :param message: The midi message to parse
    :param direction: Direction enum (INCOMING / OUTGOING)
    :param state: The state to search
    :return: The cell corresponding to the midi message or None
    """
    row_name = get_row_name(message, direction)
    if row_name is None:
        return None

    row = get_row_index(row_name, state)
    if row is None:
        return None

    column = get_column(message)
    if column is None:
        return None

    return Cell(row, column)


def get_row_index(row_name: str, state: list[list[str]]) -> int | None:
    """Returns the row index of the row matching row_name in column ROW_SIZE.
    :param row_name: The identifier of the row to find
    :param state: The 2D control state, one row per control group
    :return: Row index or None if not found
    """
    for row_index, row in enumerate(state):
        if len(row) > ROW_SIZE and row[ROW_SIZE] == row_name:
            return row_index

    return None


def get_message_value(message) -> int:
    """Returns the value of the midi message
    :param message: The midi message to parse
    :return: The value associated with the midi message
    """
    match message.type:
        case "pitchwheel":
            return message.pitch
        case "control_change":
            return message.value
        case "note_on":
            return message.velocity
        case "sysex":
            return bytes_to_int(message.data)

    return 0


def bytes_to_int(data: tuple[int, ...]) -> int:
    """Converts a tuple of bytes to an int
    :param data: The tuple of bytes to convert
    :return: The int value of the tuple of bytes
    """
    value = 0
    for byte in data:
        value = (value << 8) + byte
    return value


def get_column(message) -> int | None:
    """Returns the state column number of the midi message
    :param message: The midi message to parse
    :return: The column number of the midi message
    """
    match message.type:
        case "pitchwheel":
            return message.channel % ROW_SIZE
        case "control_change":
            return message.control % ROW_SIZE
        case "note_on":
            return message.note % ROW_SIZE

    return 0


def get_row_name(message, direction: Direction) -> str | None:
    """Returns the corresponding row identifier of the midi message
    :param message: The midi message to parse
    :param direction: INCOMING or OUTGOING
    :return: The row identifier string or None
    """
    match message.type:
        case "pitchwheel":
            return "pitchwheel_" + str(message.channel // ROW_SIZE)
        case "control_change":
            return "control_change_" + str(message.control // ROW_SIZE)
        case "note_on":
            if direction == Direction.OUTGOING:
                return "note_on_" + str(message.note // ROW_SIZE)
            else:
                return "note_led_on_" + str(message.note // ROW_SIZE)
        case "sysex":
            if len(message.data) > LCD_POSITION_INDEX and message.data[:5] == HUI_SYSEX_HEADER:
                position = message.data[LCD_POSITION_INDEX]
                if 0x00 <= position < 0x38:
                    return "lcd_line_0"
                elif 0x38 <= position < 0x70:
                    return "lcd_line_1"

    return None


def parse_state(state: list[list[str]], cell: Cell) -> tuple[str, str]:
    """Returns the row identifier and cell value for a state coordinate.
    :param state: The 2D control state, one row per control group
    :param cell: Target cell coordinate
    :return: Tuple of (row_name, cell_value)
    """
    return (state[cell.row][ROW_SIZE], state[cell.row][cell.column])
