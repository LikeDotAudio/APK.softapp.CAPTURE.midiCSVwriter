# CAPTURE.midiCSVwriter — the row schema is defined once (default/rows.json) and both sides agree with it
import csv
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
SCHEMA = json.load(open(os.path.join(HERE, "default", "rows.json"), encoding="utf-8"))


def test_default_table_has_exactly_the_schema_rows():
    rows = list(csv.reader(open(os.path.join(HERE, "default", "default_table.csv"), encoding="utf-8")))
    assert rows[0] == SCHEMA["header"]
    assert [r[8] for r in rows[1:]] == SCHEMA["rows"]
    assert all(len(r) == 9 for r in rows)


def test_every_row_the_page_reads_is_in_the_schema():
    page = open(os.path.join(REPO, "index.html"), encoding="utf-8").read()
    named = set(re.findall(r"'((?:lcd_line|pitchwheel|note_led_on|note_on|control_change)_\d+)'", page))
    assert named, "the page names no rows -- the pattern went stale"
    assert named <= set(SCHEMA["rows"]), named - set(SCHEMA["rows"])
    assert named == set(SCHEMA["page_rows"])


def test_every_row_the_parser_can_name_is_in_the_schema():
    import midiParser
    from midiParser import Direction

    class M:
        def __init__(self, type, **kw):
            self.type = type
            self.__dict__.update(kw)

    names = set()
    for n in range(128):
        names.add(midiParser.get_row_name(M("note_on", note=n), Direction.OUTGOING))
        names.add(midiParser.get_row_name(M("note_on", note=n), Direction.INCOMING))
        names.add(midiParser.get_row_name(M("control_change", control=n), Direction.INCOMING))
    for ch in range(8):
        names.add(midiParser.get_row_name(M("pitchwheel", channel=ch), Direction.INCOMING))
    for pos in (0x00, 0x40):
        names.add(midiParser.get_row_name(M("sysex", data=(0, 0, 0x66, 5, 0, pos)), Direction.INCOMING))
    assert names <= set(SCHEMA["rows"]), names - set(SCHEMA["rows"])
