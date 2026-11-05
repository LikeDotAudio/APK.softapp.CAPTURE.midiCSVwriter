# CAPTURE.midiCSVwriter — the bus transport against PLUGIN.MIDI's topic shapes, no broker
import configparser
import json
import os
import tempfile

import mido

import bus_transport as bt
import main
import midiParser

IN = "APK.audio/System/Protocols/midi/Device/Input"
OUT = "APK.audio/System/Protocols/midi/Device/Output"


def test_input_topics_become_mido_messages():
    dev, m = bt.topic_to_message(f"{IN}/Dev2/Channel1/Note/60", "100")
    assert dev == 2 and m.type == "note_on" and m.note == 60 and m.velocity == 100 and m.channel == 0
    _, m = bt.topic_to_message(f"{IN}/Dev0/Channel16/ControlChange/7", "64")
    assert m.type == "control_change" and m.channel == 15 and m.control == 7 and m.value == 64
    _, m = bt.topic_to_message(f"{IN}/Dev0/Channel3/PitchBend", "8192")
    assert m.type == "pitchwheel" and m.channel == 2 and m.pitch == 0
    _, m = bt.topic_to_message(f"{IN}/Dev0/Channel1/PitchBend", "0")
    assert m.pitch == -8192
    _, m = bt.topic_to_message(f"{IN}/Dev0/Channel1/ProgramChange", "5")
    assert m.type == "program_change" and m.program == 5
    # names, raw, outputs and junk are not events
    assert bt.topic_to_message(f"{IN}/Dev0/name", "X") is None
    assert bt.topic_to_message(f"{IN}/Dev0/Channel1/Raw/240", "1") is None
    assert bt.topic_to_message(f"{OUT}/Dev0/Channel1/Note/1", "1") is None
    assert bt.topic_to_message(f"{IN}/Dev0/Channel1/Note/1", "loud") is None


def test_messages_become_the_output_topics_plugin_midi_parses():
    # The shapes apk-midi.rs output_message() accepts (its own test, byte for byte).
    assert bt.message_to_topic(1, mido.Message("note_on", note=60, velocity=100)) == (f"{OUT}/Dev1/Channel1/Note/60", "100")
    assert bt.message_to_topic(1, mido.Message("note_off", channel=1, note=60)) == (f"{OUT}/Dev1/Channel2/Note/60", "0")
    assert bt.message_to_topic(0, mido.Message("control_change", channel=15, control=7, value=64)) == (f"{OUT}/Dev0/Channel16/ControlChange/7", "64")
    assert bt.message_to_topic(1, mido.Message("pitchwheel", pitch=0)) == (f"{OUT}/Dev1/Channel1/PitchBend", "8192")
    assert bt.message_to_topic(2, mido.Message("program_change", program=5)) == (f"{OUT}/Dev2/Channel1/ProgramChange", "5")
    assert bt.message_to_topic(0, mido.Message("sysex", data=(0, 0, 0x66, 5, 0))) == (f"{OUT}/Dev0/SysEx", "F0 00 00 66 05 00 F7")


def test_round_trip_is_lossless_for_what_the_bus_carries():
    for msg in (mido.Message("note_on", channel=3, note=12, velocity=1),
                mido.Message("control_change", channel=0, control=48, value=127),
                mido.Message("pitchwheel", channel=7, pitch=-1234)):
        topic, payload = bt.message_to_topic(4, msg)
        _, back = bt.topic_to_message(topic.replace("/Output/", "/Input/"), payload)
        assert back == msg


def test_port_directory_follows_retained_names_and_retractions():
    d = bt.PortDirectory()
    assert d.observe(f"{IN}/Dev3/name", "X-Touch-Ext 1")
    assert d.index_of("Input", "X-Touch-Ext 1") == 3
    assert d.observe(f"{IN}/Dev3/name", "")       # port left
    assert d.index_of("Input", "X-Touch-Ext 1") is None
    assert not d.observe(f"{IN}/Dev3/type", "input")


def device():
    state = [row[:] for row in main.csvReader.read_state(main.DEFAULT_TABLE)]
    return {"csv_path": "-", "state": state, "midi_read": "surf in", "midi_write": "surf out",
            "rtp_midi_read": "rtp in", "rtp_midi_write": "rtp out"}


def wired_gateway(state_topic=None):
    sent = []
    gw = bt.BusGateway([device()], lambda t, p, r: sent.append((t, p, r)), main.update_state,
                       state_topic, main.initial_messages)
    for side, n, name in (("Input", 0, "surf in"), ("Input", 1, "rtp in"),
                          ("Output", 5, "surf out"), ("Output", 6, "rtp out")):
        gw.on_publish(f"APK.audio/System/Protocols/midi/Device/{side}/Dev{n}/name", name)
    return gw, sent


def test_surface_press_goes_to_rtp_and_lands_in_note_on_row():
    gw, sent = wired_gateway()
    gw.on_publish(f"{IN}/Dev0/Channel1/Note/9", "127")
    assert sent == [(f"{OUT}/Dev6/Channel1/Note/9", "127", False)]
    state = gw.devices[0]["state"]
    assert state[midiParser.get_row_index("note_on_1", state)][1] == "127"


def test_daw_led_goes_to_surface_and_lands_in_led_row():
    gw, sent = wired_gateway()
    gw.on_publish(f"{IN}/Dev1/Channel1/Note/2", "64")
    assert sent == [(f"{OUT}/Dev5/Channel1/Note/2", "64", False)]
    state = gw.devices[0]["state"]
    assert state[midiParser.get_row_index("note_led_on_0", state)][2] == "64"


def test_page_press_goes_to_rtp_like_a_surface_press():
    gw, sent = wired_gateway("Gui/Display/MIDI_CSV_Writer")
    assert "Gui/Display/MIDI_CSV_Writer/+/press" in gw.subscriptions()
    gw.on_publish("Gui/Display/MIDI_CSV_Writer/Device0/press", '{"note": 94, "velocity": 127}')
    assert sent == [(f"{OUT}/Dev6/Channel1/Note/94", "127", False)]
    state = gw.devices[0]["state"]
    assert state[midiParser.get_row_index("note_on_11", state)][6] == "127"
    # Garbage and an unknown device are swallowed, not forwarded.
    gw.on_publish("Gui/Display/MIDI_CSV_Writer/Device0/press", "not json")
    gw.on_publish("Gui/Display/MIDI_CSV_Writer/Device9/press", '{"note": 94}')
    assert len(sent) == 1


def test_unknown_port_and_unresolved_target_send_nothing():
    gw, sent = wired_gateway()
    gw.on_publish(f"{IN}/Dev9/Channel1/Note/2", "64")   # no name known for Dev9
    assert sent == []
    gw.ports.observe(f"{OUT}/Dev6/name", "")              # rtp output left
    gw.on_publish(f"{IN}/Dev0/Channel1/Note/9", "127")
    assert sent == []


def test_replay_writes_stored_faders_and_leds_to_the_surface():
    gw, sent = wired_gateway()
    count = gw.replay_state(gw.devices[0])
    assert count == len(main.initial_messages(gw.devices[0]["state"])) == 8 + 128 + 8
    assert all(t.startswith(f"{OUT}/Dev5/") for t, _, _ in sent)


def test_state_is_published_retained_and_only_on_change():
    gw, sent = wired_gateway("APK.audio/Gui/Display/MIDI_CSV_Writer")
    assert gw.publish_state() == 1
    topic, payload, retain = sent[-1]
    assert topic == "APK.audio/Gui/Display/MIDI_CSV_Writer/Device0/state" and retain
    assert json.loads(payload)["rows"]["pitchwheel_0"] == ["0"] * 8
    assert gw.publish_state() == 0
    gw.on_publish(f"{IN}/Dev0/Channel1/PitchBend", "16383")
    assert gw.publish_state() == 1
    assert json.loads(sent[-1][1])["rows"]["pitchwheel_0"][0] == "8191"


def test_paths_resolve_against_the_repo_not_the_cwd(monkeypatch):
    with tempfile.TemporaryDirectory() as base, tempfile.TemporaryDirectory() as elsewhere:
        monkeypatch.chdir(elsewhere)
        config = configparser.ConfigParser()
        config.read_dict({"Paths": {"PATH_TO_CSV_FILE_0": "t.csv"},
                          "MIDI": {"DEVICE_COUNT": "1", "MIDI_DEVICE_INPUT_PORT_0": "a", "MIDI_DEVICE_OUTPUT_PORT_0": "b",
                                   "RTPMIDI_INPUT_PORT_0": "c", "RTPMIDI_OUTPUT_PORT_0": "d"}})
        devices = main.load_devices(config, base)
        assert devices[0]["csv_path"] == os.path.join(base, "t.csv")
        assert os.path.exists(os.path.join(base, "t.csv"))
        assert not os.path.exists(os.path.join(elsewhere, "t.csv"))


def test_example_config_is_complete():
    config, path = main.read_config(os.path.join(main.REPO, "config.ini.example"))
    assert not config.has_section("Transport")      # one transport: PLUGIN.MIDI's topics
    with tempfile.TemporaryDirectory() as base:
        assert len(main.load_devices(config, base)) == int(config.get("MIDI", "DEVICE_COUNT"))


def test_sysex_both_ways_and_refusals():
    dev, m = bt.topic_to_message(f"{IN}/Dev3/SysEx", "F0 00 00 66 05 00 12 00 48 F7")
    assert dev == 3 and m.type == "sysex" and m.data == (0, 0, 0x66, 5, 0, 0x12, 0, 0x48)
    assert bt.topic_to_message(f"{IN}/Dev3/SysEx", "f07e7f0601f7")[1].data == (0x7E, 0x7F, 6, 1)
    for bad in ("F0 00 80 F7", "90 3C 40", "F0", "zz"):
        assert bt.topic_to_message(f"{IN}/Dev3/SysEx", bad) is None


def test_hui_lcd_sysex_from_the_daw_lands_in_the_lcd_row_and_reaches_the_surface():
    gw, sent = wired_gateway()
    # HUI LCD: header 00 00 66 05 00, segment 0x12 position, "HI"
    gw.on_publish(f"{IN}/Dev1/SysEx", "F0 00 00 66 05 00 00 48 49 F7")
    assert sent == [(f"{OUT}/Dev5/SysEx", "F0 00 00 66 05 00 00 48 49 F7", False)]
    state = gw.devices[0]["state"]
    assert state[midiParser.get_row_index("lcd_line_0", state)][0].startswith("HI")


VECTORS = os.path.join(main.REPO, "..", "..", "..", "..", "POD.THICK", "PLUGINS", "PLUGIN.MIDI", "SRC", "vectors", "midi_wire.json")


def test_agrees_with_plugin_midi_wire_vectors():
    """PLUGIN.MIDI's own grammar vectors (read-only, when that checkout is beside this one)."""
    import pytest
    if not os.path.isfile(VECTORS):
        pytest.skip("PLUGIN.MIDI checkout not beside this one")
    doc = json.load(open(VECTORS))
    assert doc["root"] == "APK.audio/System/Protocols/midi/Device"
    checked = 0
    for case in doc["output"]:
        if case.get("refused") or not case["topic"].endswith("/SysEx") and "/Channel0/" in case["topic"]:
            continue
        # what we publish must be what the plugin turns into these bytes: rebuild our message from the bytes
        b = case["bytes"]
        msg = mido.Message.from_bytes(b if b[0] != 0xC0 else b[:2]) if b[0] < 0xF0 else mido.Message("sysex", data=b[1:-1])
        topic, payload = bt.message_to_topic(case["port"], msg)
        assert topic == doc["root"] + "/" + case["topic"], case
        if case["topic"].endswith("/SysEx"):
            assert bt.parse_sysex(payload) == bt.parse_sysex(case["payload"])
        else:
            assert payload == case["payload"] or (msg.type == "note_off" and payload == "0")
        checked += 1
    for case in doc["input"]:
        if "/Raw/" in case["path"]:
            continue          # clock / system realtime: nothing a HUI surface state needs
        b = case["bytes"]
        msg = mido.Message.from_bytes(b) if b[0] < 0xF0 else mido.Message("sysex", data=b[1:-1])
        got = bt.topic_to_message(doc["root"] + "/Input/Dev0/" + case["path"], case["payload"])
        assert got is not None, case
        want = msg if msg.type != "note_off" else mido.Message("note_on", channel=msg.channel, note=msg.note, velocity=0)
        assert got[1] == want, case
        checked += 1
    assert checked >= 10


def test_topics_are_the_contracts_and_unchanged_on_the_wire():
    """PLAN-3433.01: minted by apkaudio_contracts, the same strings as before."""
    assert bt.ROOT == "APK.audio/System/Protocols/midi/Device"
    assert (bt.INPUT, bt.OUTPUT) == (IN, OUT)
    assert bt.STATE_TOPIC_DEFAULT == "APK.audio/Gui/Display/MIDI_CSV_Writer"


class _FakePaho:
    """paho.mqtt.client, as much of it as connect() touches."""

    class Client:
        def __init__(self, *args, client_id=None):
            self.client_id, self.login, self.target = client_id, None, None

        def username_pw_set(self, username, password):
            self.login = (username, password)

        def reconnect_delay_set(self, **_):
            pass

        def connect_async(self, host, port):
            self.target = (host, port)


def _fake_paho(monkeypatch):
    import sys
    import types
    paho = types.ModuleType("paho")
    mqtt = types.ModuleType("paho.mqtt")
    mqtt.client = _FakePaho
    paho.mqtt = mqtt
    monkeypatch.setitem(sys.modules, "paho", paho)
    monkeypatch.setitem(sys.modules, "paho.mqtt", mqtt)
    monkeypatch.setitem(sys.modules, "paho.mqtt.client", _FakePaho)


def test_the_gateway_logs_in_from_the_environment(monkeypatch):
    """The operator ACL refuses anonymous sessions (PLAN-3433.01, DS-04)."""
    _fake_paho(monkeypatch)
    env = {"APK_MQTT_USERNAME": "operator", "APK_MQTT_PASSWORD": "s3cret"}
    client = bt.connect("broker", 1883, "capture-midicsvwriter", env=env)
    assert client.login == ("operator", "s3cret") and client.target == ("broker", 1883)
    assert bt.connect("broker", 1883, "x", env={}).login is None            # unset: anonymous
    assert bt.connect("broker", 1883, "x", env={"APK_MQTT_USERNAME": "u"}).login is None   # half set: anonymous
