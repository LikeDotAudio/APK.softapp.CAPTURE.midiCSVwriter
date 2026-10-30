# CAPTURE.midiCSVwriter — HUI/MCU surface ↔ rtpMIDI pass-through, state kept in a CSV table

import csv
from Cell import Cell


def write_state(file_path: str, state: list[list[str]]) -> None:
    """Writes the full 2D control state to the specified CSV file path.
    :param file_path: Path to the target CSV file
    :param state: 2D state of string values
    """
    with open(file_path, "w", newline="", encoding="utf-8") as file:
        csv_writer = csv.writer(file)
        csv_writer.writerows(state)