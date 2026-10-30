# CAPTURE.midiCSVwriter — HUI/MCU surface ↔ rtpMIDI pass-through, state kept in a CSV table

import csv
from Cell import Cell


def read(file_path: str, cell: Cell) -> int:
    """Reads the csv file and returns the value at the cell coordinate.
    :param file_path: The path to the csv file
    :param cell: The cell to read from
    """
    with open(file_path, "r", encoding="utf-8") as file:
        csv_reader = list(csv.reader(file))

    try:
        value = int(csv_reader[cell.row][cell.column])
    except (IndexError, ValueError) as e:
        print(f"Read error at cell ({cell.row}, {cell.column}): {e}")
        return 0

    return value


def read_state(file_path: str) -> list[list[str]]:
    """Reads the csv file and returns the full 2D control state.
    :param file_path: The path to the csv file
    :return: The state read from the csv file
    """
    with open(file_path, "r", encoding="utf-8") as file:
        state = list(csv.reader(file))

    return state