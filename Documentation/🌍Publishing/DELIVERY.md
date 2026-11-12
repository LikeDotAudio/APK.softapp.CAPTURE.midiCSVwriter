# Delivery — CAPTURE.midiCSVwriter

## Build and test
No build step. Tests: `python3 -m pytest -q scripts` (26 passed, 2026-10-30; no broker or hardware needed). Dependencies: `pip install -r requirements.txt`. No CI workflow in this repo — the one command above is the check, run by hand before a push.

## Where it lands
- **apk.audio** — on every push to the APK.audio root's `main`, `.github/workflows/ci.yml` uploads the Softapps tree over FTPS (`.apk.scripts/deploy.py (root)`, which drops `*.py`), so the page is at `https://apk.audio/APK:Softapps/CAPTURE/CAPTURE.midiCSVwriter/index.html`, with no table beside it (`hui_data*.csv` is untracked live state), so it reads "Offline". This repo reaches that run through a submodule bump in the root (`.apk.scripts/deploy_all.py`).
- **The page** — the whole Softapps tree is copied into two images: WEB.Frontend-Assets (`PODS/POD.THIN/WEB.Frontend-Assets/Docker/Dockerfile`, `COPY PODS/POD.THIN/Softapps /srv/www/Softapps`) and Storage-Portal (`PODS/POD.database/DATABASE.server.SQL/Docker/Dockerfile`, served on `:8080` under `/Softapps/`). So on a node it is at `http://<node>:8080/Softapps/CAPTURE/CAPTURE.midiCSVwriter/index.html`, and the OS launcher lists it from `display.json`. After an edit: `up-stack.sh WEB.Frontend-Assets` and `up-stack.sh DATABASE.server.SQL`.
- **What the baked page shows** — no table (none is tracked since 2026-10-30), so its beacon says Offline. Live state only appears where the gateway writes into the folder the page is served from (a local checkout behind any static server).
- **The gateway** — never shipped. The root `.dockerignore` keeps `PODS/POD.THIN/Softapps/**/*.py` out of every image and the FTPS deploy skips `.py`; it runs from a checkout. It needs only the broker and a running Plugin-MIDI, which holds the ports, so it can run on any machine on the bus.

## Not automated
Tests, the submodule bump, the image rebuilds after an edit, and the gateway's install (`pip install -r requirements.txt`, `cp config.ini.example config.ini`) and start.

Repository: `https://github.com/LikeDotAudio/APK.softapp.CAPTURE.midiCSVwriter.git`

## Delivered from the 2026-10-30 audit
- **On PLUGIN.MIDI's bus topics, not its own ports** — new `scripts/bus_transport.py`: subscribes `APK.audio/System/Protocols/midi/Device/Input/#` and `…/Output/+/name`, resolves configured port names to PLUGIN.MIDI's current `Dev{n}` from its retained `name` topics, translates Note/ControlChange/PitchBend/ProgramChange to `mido` messages, updates the table and forwards to `…/Output/Dev{m}/…` in the shapes `apk-midi.rs output_message()` parses; the surface replay (`main.initial_messages`) goes the same way. Only the HUI translation is left here. PLUGIN.MIDI was read, not changed. Verified: `python3 -m pytest -q scripts` (translation both ways, port resolution and retraction, forwarding, replay — fake client, no broker).
- **Surface state on the bus** — the bus transport publishes each device's table retained at `APK.audio/Gui/Display/MIDI_CSV_Writer/Device<n>/state` (JSON `{device, surface, rows}`), on change only — so the `display.json` topic is now live. `index.html` now loads the shared `/FrontEnd/shared/apk-bus.js` (W09), subscribes `…/Device0/state`, draws from it and stops the CSV poll on the first message; with no broker (e.g. the public static host) it keeps polling `./hui_data.csv`. Verified: `node --check` on the page script (no broker run in this session). Verified: `test_state_is_published_retained_and_only_on_change`.
- **Row schema defined once** — `scripts/default/rows.json` (header, row names in order, the rows the page reads); `scripts/test_rows_schema.py` checks `default_table.csv`, every row `midiParser` can name, and every row `index.html` reads against it. Verified: pytest.
- **Live state and per-machine config untracked** — `hui_data.csv` and `config.ini` removed from the index (`git rm --cached`, local files kept) and gitignored (`hui_data*.csv`, `config.ini`); `config.ini.example` carries every key with placeholder port names; `read_config()` falls back to it. Pinned `requirements.txt` added. Verified: `test_example_config_is_complete`.
- **Paths relative to the repo, not the cwd** — `main.resolve()` / `load_devices(config, base)` resolve table paths against the config's folder; `--config` added; the test no longer pushes `scripts/` onto `sys.path` (pytest's prepend import mode). Verified: `test_paths_resolve_against_the_repo_not_the_cwd`, and `python3 …/scripts/main.py --help` from `/tmp`.
- **No MIDI port opened here at all** (final round) — PLUGIN.MIDI now carries SysEx both ways (a0e46ce: `Input|Output/Dev<n>/SysEx`, hex `F0 … F7`), so `bus_transport.py` translates SysEx too (`parse_sysex` / `sysex_hex`, PLUGIN.MIDI's rule: 7-bit data between F0 and F7, else refused) and the `mido` direct-port transport (`handle_midi_input`, `listen_to_midi`, `init_device_from_state`, `run_mido`, `update_csv`, `--transport`, `[Transport] MODE`) is removed; `python-rtmidi` dropped from `requirements.txt`. A HUI LCD SysEx from the DAW lands in `lcd_line_0` and is forwarded to the surface. Verified: `python3 -m pytest -q scripts` → 26 passed, including `test_agrees_with_plugin_midi_wire_vectors` against PLUGIN.MIDI's `vectors/midi_wire.json` (read-only).

## Delivered 2026-11-11 – 2026-11-12

From this repository's own commits (the commit message is the record):

- vendor: apk-contracts web bundle refreshed from contracts/generated/web (report.ts: LogLine + ProblemRecord, System/Problems family) (`45d6fd1`)
- vendor/apk-softapp: re-vendored — every problem card is reported through the SDK (ROAD-3695 step 2) (`1fa86f6`)
- vendor: apk-contracts web bundle refreshed from contracts/generated/web (five report codes, ROAD-3695; unit-gate, ROAD-3684) (`c941b49`)
- re-vendor apk-contracts web bundle: contracts 2.4.0 retires APK.audio/Tests/{suite} (ROAD-3729) (`ee65242`)
- wiki: lanes, README and smoke result refreshed (wiki.py + smoke.py) (`319bdeb`)
- vendor: apk-contracts re-vendored (contracts gained the youtube_audio problem codes, root f013ba68a) (`d0a6e7d`)
- vendor/apk-contracts: refresh to contracts/generated/web after ROAD-3759 (contracts split; CHAT_TOPIC origin note) (`c6741f0`)
- vendor: apk-softapp / apk-table re-joined from their parts (one GENERATED banner line; ROAD-3762) (`80b798c`)

## Releases
- **Released `2.0.0`, tag `v2.0.0`** (2026-11-01, ROAD-3452, the owner's V2) — no SDK pin; every manifest says 2.0.0; GitHub release `v2.0.0`.
