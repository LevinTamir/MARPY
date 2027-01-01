"""Talk to a fake dongle over a pseudo-terminal (Linux/macOS only)."""

import time

import pytest

from fake_dongle import DONGLE_MAC, ROBOT_MAC, FakeDongle
from marpy_dongle import protocol
from marpy_dongle.serial_link import DongleLink


@pytest.fixture
def dongle():
    fake = FakeDongle()
    yield fake
    fake.close()


def _collect(link, seconds):
    frames = []
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        frames += link.receive()
        time.sleep(0.005)
    return frames


def test_handshake_and_telemetry(dongle):
    link = DongleLink.open(dongle.device, timeout=2.0)
    assert link is not None
    assert link.addr == DONGLE_MAC
    assert link.info.link_version == protocol.LINK_VERSION
    assert link.info.channel == 6
    assert link.info.paired_count == 1

    frames = _collect(link, 0.4)
    types = {f.type for f in frames}
    assert {protocol.MSG_JOINT_STATE, protocol.MSG_IMU, protocol.MSG_STATUS} <= types
    assert all(f.addr == ROBOT_MAC and f.rssi == -40 for f in frames
               if f.type != protocol.MSG_DONGLE_INFO)
    assert link.bad_frames == 0
    link.close()


def test_commands_reach_the_radio(dongle):
    link = DongleLink.open(dongle.device, timeout=2.0)
    link.send(protocol.MSG_CMD_VEL, ROBOT_MAC, protocol.pack_cmd_vel(0.2, -0.7))
    link.send(protocol.MSG_HEARTBEAT, ROBOT_MAC)
    time.sleep(0.2)
    link.close()

    sent = [f for f in dongle.sent_to_robot]
    assert [f.type for f in sent] == [protocol.MSG_CMD_VEL, protocol.MSG_HEARTBEAT]
    assert sent[0].addr == ROBOT_MAC
    assert sent[0].payload == protocol.pack_cmd_vel(0.2, -0.7)
    assert sent[1].seq == (sent[0].seq + 1) & 0xFF


def test_survives_line_noise(dongle):
    link = DongleLink.open(dongle.device, timeout=2.0)
    dongle.inject(b"\x13\x37garbage without terminator")
    frames = _collect(link, 0.3)
    assert any(f.type == protocol.MSG_JOINT_STATE for f in frames)
    assert link.bad_frames >= 1
    link.close()


def test_open_fails_cleanly_without_dongle(tmp_path):
    assert DongleLink.open(str(tmp_path / "no_such_port")) is None


def test_open_times_out_on_silent_device():
    import os
    import pty
    master, slave = pty.openpty()
    try:
        start = time.monotonic()
        assert DongleLink.open(os.ttyname(slave), timeout=0.5) is None
        assert time.monotonic() - start < 2.0
    finally:
        os.close(master)
        os.close(slave)
