# CAPTURE.midiCSVwriter character

A translator that stays out of the way and keeps the receipts in a table.

## What it cares about

- **One owner for each port.** "PLUGIN.MIDI is the only port owner." (`scripts/bus_transport.py`).
- **Names, not positions.** "identity is the port name, not its position" (`scripts/bus_transport.py`).
- **All or nothing at start.** "a bad entry fails the whole start instead of stranding the threads of the devices before it" (`scripts/main.py:154`).
- **No traceback for a human mistake.** "the mistake said plainly" (`scripts/main.py` `start`).
- **A page that admits it is stale.** The beacon turns red with "Offline / Error loading CSV".

## Voice

Friendly to the next reader: the module header gives the whole topic grammar. The one-card rule for errors says why: "so a 500 ms poll that keeps failing is one card, not a flood." (`index.html`).

## Odd choices

- State is a CSV table, not an object model. The last column names each row.
- A browser button press is not treated as a write to hardware. The owner ruled that on 2026-11-05 (ROAD-3513).

## Scars

The gateway once opened MIDI ports itself with `mido`. That path was removed on 2026-10-30, when `PLUGIN.MIDI` became the only owner. The login and topics moved to the contracts so that a broker with an access list lets the gateway in (PLAN-3433.01).
