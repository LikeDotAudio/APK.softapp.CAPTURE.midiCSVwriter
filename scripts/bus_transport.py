# CAPTURE.midiCSVwriter — the HUI gateway on the bus: PLUGIN.MIDI owns the ports
"""Bus transport: talk MIDI through PLUGIN.MIDI's topics instead of opening ports.

PLUGIN.MIDI (PODS/POD.THICK/PLUGINS/PLUGIN.MIDI, container Plugin-MIDI) is the
one process that holds the ALSA sequencer. It republishes every port's input
and sends what arrives on its output tree:

  APK.audio/System/Protocols/midi/Device/Input/Dev{n}/name           retained port name
  APK.audio/System/Protocols/midi/Device/Input/Dev{n}/Channel{c}/Note/{note}        velocity
  APK.audio/System/Protocols/midi/Device/Input/Dev{n}/Channel{c}/ControlChange/{cc} value
  APK.audio/System/Protocols/midi/Device/Input/Dev{n}/Channel{c}/PitchBend          0..16383
  APK.audio/System/Protocols/midi/Device/Input/Dev{n}/Channel{c}/ProgramChange      program
  APK.audio/System/Protocols/midi/Device/Output/Dev{n}/...           the same shapes, sent

Channels are 1-based on the bus. `Dev{n}` is an enumeration index, so it is
never configured: config.ini names ports and this module resolves each name to
its current index from the retained `name` topics (identity is the port name,
not its position).

SysEx (the HUI LCD lines) rides whole, as hex bytes `F0 … F7`:
  APK.audio/System/Protocols/midi/Device/Input/Dev{n}/SysEx    and   …/Output/Dev{n}/SysEx
(PLUGIN.MIDI a0e46ce, its src/wire.rs; vectors/midi_wire.json pins the grammar
and tests/test_bus_transport.py reads it when the checkout is beside this one).
So nothing here opens a MIDI port: PLUGIN.MIDI is the only port owner.

This module holds only the translation; the paho client is built in
`connect()` and passed in, so the gateway is tested with a fake client.

THE TOPICS AND THE LOGIN ARE THE CONTRACT'S (PLAN-3433.01): every topic below
is minted by `apkaudio_contracts.families` and the session authenticates with
`apkaudio_contracts.broker_auth` (APK_MQTT_USERNAME / APK_MQTT_PASSWORD), so a
broker under the operator ACL lets the gateway in. The package is the
installed one (`pip install <checkout>/contracts/python`), else the nearest
ancestor's `contracts/python` — in the monorepo that is the root's.
"""

from __future__ import annotations

import json
import os
import re
import sys
import threading
import time
from typing import Callable

import mido

import midiParser
from midiParser import Direction


def _contracts_on_path() -> None:
    """Installed apkaudio_contracts, else the checkout's own contracts/python."""
    try:
        import apkaudio_contracts  # noqa: F401
        return
    except ImportError:
        pass
    folder = os.path.dirname(os.path.abspath(__file__))
    while True:
        candidate = os.path.join(folder, "contracts", "python")
        if os.path.isdir(os.path.join(candidate, "apkaudio_contracts")):
            sys.path.insert(0, candidate)
            return
        parent = os.path.dirname(folder)
        if parent == folder:
            return
        folder = parent


_contracts_on_path()
from apkaudio_contracts import broker_auth  # noqa: E402
from apkaudio_contracts import families  # noqa: E402

# PLUGIN.MIDI's retained device tree (legacy family `midiDeviceTree`).
ROOT = families.topic("protocols", proto="midi", path=["Device"])
# Where the surface state goes when config.ini names no [Bus] STATE_TOPIC.
STATE_TOPIC_DEFAULT = families.topic("gui", segments=["Display", "MIDI_CSV_Writer"])
INPUT = ROOT + "/Input"
OUTPUT = ROOT + "/Output"

_INPUT_EVENT = re.compile(
    r"^" + re.escape(INPUT) + r"/Dev(\d+)/Channel(\d+)/(Note|ControlChange|PitchBend|ProgramChange)(?:/(\d+))?$"
)
_INPUT_SYSEX = re.compile(r"^" + re.escape(INPUT) + r"/Dev(\d+)/SysEx$")
_PORT_NAME = re.compile(r"^" + re.escape(ROOT) + r"/(Input|Output)/Dev(\d+)/name$")


def parse_sysex(text: str) -> bytes | None:
    """Hex bytes off the bus (spaces optional, any case) -> F0 … F7 with 7-bit
    data between, else None (PLUGIN.MIDI's parse_sysex rule)."""
    digits = re.sub(r"\s+", "", text or "")
    if len(digits) < 4 or len(digits) % 2 or not re.fullmatch(r"[0-9A-Fa-f]+", digits):
        return None
    raw = bytes.fromhex(digits)
    if raw[0] != 0xF0 or raw[-1] != 0xF7 or any(b > 0x7F for b in raw[1:-1]):
        return None
    return raw


def sysex_hex(raw: bytes) -> str:
    return " ".join(f"{b:02X}" for b in raw)


def topic_to_message(topic: str, payload: str):
    """An Input event topic + payload -> (port index, mido.Message), or None."""
    s = _INPUT_SYSEX.match(topic)
    if s:
        raw = parse_sysex(payload)
        return None if raw is None else (int(s.group(1)), mido.Message("sysex", data=raw[1:-1]))
    m = _INPUT_EVENT.match(topic)
    if not m:
        return None
    dev, channel, kind, data1 = int(m.group(1)), int(m.group(2)), m.group(3), m.group(4)
    wire_channel = max(0, min(15, channel - 1))
    try:
        value = int(payload.strip() or "0")
    except ValueError:
        return None
    if kind == "Note":
        if data1 is None:
            return None
        # HUI speaks note_on with velocity 0 for release; PLUGIN.MIDI publishes
        # note-off as 0 too, so both become note_on velocity 0 here.
        msg = mido.Message("note_on", channel=wire_channel, note=int(data1) & 0x7F, velocity=value & 0x7F)
    elif kind == "ControlChange":
        if data1 is None:
            return None
        msg = mido.Message("control_change", channel=wire_channel, control=int(data1) & 0x7F, value=value & 0x7F)
    elif kind == "PitchBend":
        # Bus carries the raw 14-bit value; mido's pitch is signed, centre 0.
        msg = mido.Message("pitchwheel", channel=wire_channel, pitch=max(0, min(16383, value)) - 8192)
    else:
        msg = mido.Message("program_change", channel=wire_channel, program=value & 0x7F)
    return dev, msg


def message_to_topic(dev: int, msg) -> tuple[str, str] | None:
    """A mido message -> (Output topic, payload) for port index `dev`, or None
    for a message PLUGIN.MIDI cannot send (clock, ...)."""
    if msg.type == "sysex":
        return f"{OUTPUT}/Dev{dev}/SysEx", sysex_hex(bytes([0xF0, *msg.data, 0xF7]))
    base = f"{OUTPUT}/Dev{dev}/Channel{getattr(msg, 'channel', 0) + 1}"
    if msg.type == "note_on":
        return f"{base}/Note/{msg.note}", str(msg.velocity)
    if msg.type == "note_off":
        return f"{base}/Note/{msg.note}", "0"
    if msg.type == "control_change":
        return f"{base}/ControlChange/{msg.control}", str(msg.value)
    if msg.type == "pitchwheel":
        return f"{base}/PitchBend", str(msg.pitch + 8192)
    if msg.type == "program_change":
        return f"{base}/ProgramChange", str(msg.program)
    return None


class PortDirectory:
    """Port name <-> current Dev index, per side, from the retained `name` topics."""

    def __init__(self) -> None:
        self._by_index: dict[str, dict[int, str]] = {"Input": {}, "Output": {}}

    def observe(self, topic: str, payload: str) -> bool:
        """Take a `…/Dev{n}/name` publish; True when it was one. An empty
        payload is the plugin retracting a port that left."""
        m = _PORT_NAME.match(topic)
        if not m:
            return False
        side, index = m.group(1), int(m.group(2))
        name = payload.strip()
        if name:
            self._by_index[side][index] = name
        else:
            self._by_index[side].pop(index, None)
        return True

    def index_of(self, side: str, name: str) -> int | None:
        for index, known in self._by_index[side].items():
            if known == name:
                return index
        return None

    def name_of(self, side: str, index: int) -> str | None:
        return self._by_index[side].get(index)


class BusGateway:
    """The pass-through of main.py, with PLUGIN.MIDI's topics as the ports.

    surface input  --(OUTGOING, note_on -> note_on_<n>)-->  rtpMIDI output
    rtpMIDI input  --(INCOMING, note_on -> note_led_on_<n>)--> surface output

    `publish(topic, payload, retain)` is the only way out, so a test passes a
    recorder. `update_state` and `initial_messages` are main's (passed in, so
    this module does not import the script that runs it).
    """

    def __init__(self, devices: list[dict], publish: Callable[[str, str, bool], None],
                 update_state: Callable, state_topic: str | None = None,
                 initial_messages: Callable | None = None) -> None:
        self.devices = devices
        self.initial_messages = initial_messages
        self.publish = publish
        self.update_state = update_state
        self.state_topic = state_topic
        self.ports = PortDirectory()
        self.lock = threading.Lock()
        self.dropped = 0
        self._published_state: dict[int, str] = {}

    def subscriptions(self) -> list[str]:
        subs = [INPUT + "/#", OUTPUT + "/+/name"]
        if self.state_topic:
            subs.append(f"{self.state_topic}/+/press")
        return subs

    def on_press(self, topic: str, payload: str) -> bool:
        """A button pressed on the PAGE (`<state_topic>/Device{n}/press`, JSON
        `{"note": 94, "velocity": 127}`) is a press on the surface: it goes to
        the DAW side and lands in the note_on row, exactly as the hardware's
        would. The transport bar sends press then release (velocity 0).
        True when the topic was a press (handled or refused)."""
        if not self.state_topic or not topic.startswith(self.state_topic + "/Device") \
                or not topic.endswith("/press"):
            return False
        try:
            n = int(topic[len(self.state_topic) + len("/Device"):-len("/press")])
            doc = json.loads(payload)
            note, velocity = int(doc["note"]), int(doc.get("velocity", 127))
            channel = int(doc.get("channel", 0))
        except (ValueError, KeyError, TypeError):
            return True
        if not 0 <= n < len(self.devices):
            return True
        device = self.devices[n]
        msg = mido.Message("note_on", channel=max(0, min(15, channel)),
                           note=note & 0x7F, velocity=velocity & 0x7F)
        with self.lock:
            self.update_state(device["state"], msg, Direction.OUTGOING)
        self.send(device["rtp_midi_write"], msg)
        return True

    def on_publish(self, topic: str, payload: str) -> None:
        """One bus publish in: resolve ports, translate, update state, forward."""
        if self.ports.observe(topic, payload):
            return
        if self.on_press(topic, payload):
            return
        parsed = topic_to_message(topic, payload)
        if parsed is None:
            return
        dev, msg = parsed
        source = self.ports.name_of("Input", dev)
        if source is None:
            return
        for device in self.devices:
            if source == device["midi_read"]:
                direction, target = Direction.OUTGOING, device["rtp_midi_write"]
            elif source == device["rtp_midi_read"]:
                direction, target = Direction.INCOMING, device["midi_write"]
            else:
                continue
            with self.lock:
                self.update_state(device["state"], msg, direction)
            self.send(target, msg)

    def send(self, port_name: str, msg) -> bool:
        index = self.ports.index_of("Output", port_name)
        if index is None:
            return False
        out = message_to_topic(index, msg)
        if out is None:
            self.dropped += 1
            return False
        self.publish(out[0], out[1], False)
        return True

    def replay_state(self, device: dict) -> int:
        """Write the stored faders/LEDs back to the surface (main.initial_messages)."""
        sent = 0
        for msg in (self.initial_messages(device["state"]) if self.initial_messages else []):
            sent += self.send(device["midi_write"], msg)
        return sent

    def state_document(self, n: int) -> str:
        device = self.devices[n]
        with self.lock:
            rows = {row[midiParser.ROW_SIZE]: row[: midiParser.ROW_SIZE]
                    for row in device["state"] if len(row) > midiParser.ROW_SIZE}
        return json.dumps({"device": n, "surface": device["midi_read"], "rows": rows}, sort_keys=True)

    def publish_state(self) -> int:
        """Retained surface state at `<state_topic>/Device{n}/state`, on change only."""
        if not self.state_topic:
            return 0
        published = 0
        for n in range(len(self.devices)):
            doc = self.state_document(n)
            if self._published_state.get(n) != doc:
                self.publish(f"{self.state_topic}/Device{n}/state", doc, True)
                self._published_state[n] = doc
                published += 1
        return published


def connect(host: str, port: int, client_id: str, env=None):
    """A paho client on either API generation (1.x / 2.x), the same callback
    shape the plugin runner uses, logged in from APK_MQTT_USERNAME/_PASSWORD
    when the environment sets them (else anonymous, as broker_auth rules)."""
    import paho.mqtt.client as mqtt
    version = getattr(mqtt, "CallbackAPIVersion", None)
    client = mqtt.Client(version.VERSION2, client_id=client_id) if version else mqtt.Client(client_id=client_id)
    print(f"midiCSVwriter: bus {host}:{port} {broker_auth.apply(client, env)}", flush=True)
    client.reconnect_delay_set(min_delay=1, max_delay=30)
    client.connect_async(host, port)
    return client


def run(devices: list[dict], update_state: Callable, initial_messages: Callable,
        host: str, port: int, state_topic: str | None, stop_flag: threading.Event,
        period: float, on_tick: Callable[[], None] | None = None) -> None:
    """Run the gateway on the bus until `stop_flag` is set."""
    client = connect(host, port, "capture-midicsvwriter")
    gateway = BusGateway(devices, lambda t, p, r: client.publish(t, p, qos=0, retain=r),
                         update_state, state_topic, initial_messages)
    replayed = set()

    def on_connect(c, _userdata, _flags, _rc, *_rest):
        # Subscribed on every CONNACK: a clean session forgets subscriptions.
        for sub in gateway.subscriptions():
            c.subscribe(sub)

    def on_message(_c, _userdata, message):
        gateway.on_publish(message.topic, message.payload.decode("utf-8", "replace"))

    client.on_connect = on_connect
    client.on_message = on_message
    client.loop_start()
    try:
        while not stop_flag.is_set():
            for n, device in enumerate(devices):
                # Replay once the surface's output port is known.
                if n not in replayed and gateway.ports.index_of("Output", device["midi_write"]) is not None:
                    gateway.replay_state(device)
                    replayed.add(n)
            gateway.publish_state()
            if on_tick:
                on_tick()
            time.sleep(period)
    finally:
        client.loop_stop()
        client.disconnect()
