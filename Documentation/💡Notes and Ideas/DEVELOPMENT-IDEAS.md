# CAPTURE.midiCSVwriter development ideas

Roadmap items live only in the APK.audio root `roadmap.htm`.

- **Translate on the bus, not on the port.** Any number of translators can use one port owner.
- **A state table that wakes the surface.** Stored faders and LEDs go back to the hardware at start.
- **The bus first, the file second.** The page uses the retained state if a broker exists, and the CSV if not.
- **One schema file for the table.** Parser, default table and page are tested against `rows.json`.
- **A true-HUI transport is different.** The page uses Mackie note numbers; a HUI zone and port transport would need its own mapping.
