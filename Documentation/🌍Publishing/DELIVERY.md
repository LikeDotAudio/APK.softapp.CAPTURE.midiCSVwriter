# Delivery — CAPTURE.midiCSVwriter

## Build and test
No build step. Tests: `python3 -m pytest -q scripts/test_midi_csv_writer.py` (9 passed, 2026-10-30). No CI workflow in this repo — nothing runs the tests automatically.

## Where it lands
- **apk.audio** — on every push to the APK.audio root's `main`, `.github/workflows/ci.yml` uploads the Softapps tree over FTPS (`PODS/POD.THIN/WEB.Frontend-Assets/.apk.scripts/deploy.py`, which drops `*.py`), so the page is at `https://apk.audio/APK:Softapps/CAPTURE/CAPTURE.midiCSVwriter/index.html`, showing the committed `hui_data.csv`. This repo reaches that run through a submodule bump in the root (`.apk.scripts/deploy_all.py`).
- **The page** — the whole Softapps tree is copied into two images: WEB.Frontend-Assets (`PODS/POD.THIN/WEB.Frontend-Assets/Docker/Dockerfile`, `COPY PODS/POD.THIN/Softapps /srv/www/Softapps`) and Storage-Portal (`PODS/POD.database/DATABASE.server.SQL/Docker/Dockerfile`, served on `:8080` under `/Softapps/`). So on a node it is at `http://<node>:8080/Softapps/CAPTURE/CAPTURE.midiCSVwriter/index.html`, and the OS launcher lists it from `display.json`. After an edit: `up-stack.sh WEB.Frontend-Assets` and `up-stack.sh DATABASE.server.SQL`.
- **What the baked page shows** — the committed `hui_data.csv`, frozen at build time. Live state only appears where the gateway writes into the folder the page is served from (a local checkout behind any static server).
- **The gateway** — never shipped. The root `.dockerignore` keeps `PODS/POD.THIN/Softapps/**/*.py` out of every image and the FTPS deploy skips `.py`; it runs only from a checkout on the machine the MIDI hardware is plugged into.

## Not automated
Tests, the submodule bump, the image rebuilds after an edit, and the gateway's install (`pip install mido python-rtmidi`) and start.

Repository: `https://github.com/LikeDotAudio/APK.softapp.CAPTURE.midiCSVwriter.git`
