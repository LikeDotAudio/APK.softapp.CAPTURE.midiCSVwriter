# CAPTURE.midiCSVwriter — HUI/MCU surface ↔ rtpMIDI pass-through, state kept in a CSV table

class Cell:
    """Represents a coordinate cell (row, column) in the HUI CSV state matrix."""
    def __init__(self, row: int, column: int) -> None:
        self.row = row
        self.column = column

    def __repr__(self) -> str:
        return f"Cell(row={self.row}, column={self.column})"

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Cell):
            return False
        return self.row == other.row and self.column == other.column