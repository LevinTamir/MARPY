import random
import struct

import pytest

from marpy_dongle import protocol


def test_crc16_known_value():
    # Standard check value for CRC-16/CCITT-FALSE.
    assert protocol.crc16(b"123456789") == 0x29B1


@pytest.mark.parametrize("data, encoded", [
    (b"", b"\x01"),
    (b"\x00", b"\x01\x01"),
    (b"\x00\x00", b"\x01\x01\x01"),
    (b"\x11\x22\x00\x33", b"\x03\x11\x22\x02\x33"),
    (b"\x11\x00\x00\x00", b"\x02\x11\x01\x01\x01"),
])
def test_cobs_reference_vectors(data, encoded):
    assert protocol.cobs_encode(data) == encoded
    assert protocol.cobs_decode(encoded) == data


def test_cobs_roundtrip_random():
    rng = random.Random(1)
    for length in list(range(0, 40)) + [253, 254, 255, 256, 257, 508, 600]:
        for zero_chance in (0.0, 0.1, 1.0):
            data = bytes(0 if rng.random() < zero_chance else rng.randrange(1, 256)
                         for _ in range(length))
            encoded = protocol.cobs_encode(data)
            assert 0 not in encoded
            assert protocol.cobs_decode(encoded) == data


def test_cobs_decode_rejects_garbage():
    with pytest.raises(ValueError):
        protocol.cobs_decode(b"\x05\x01")      # block longer than the data
    with pytest.raises(ValueError):
        protocol.cobs_decode(b"\x02\x01\x00")  # zero inside


def test_frame_matches_firmware_bytes():
    # Golden frame produced by marpy_serial_pack() in marpy_link.h for
    # type=CMD_VEL seq=7 addr=24:6F:28:A1:B2:C3 rssi=0 payload=(0.25, -1.5).
    addr = bytes.fromhex("246f28a1b2c3")
    frame = protocol.encode_frame(protocol.MSG_CMD_VEL, 7, addr,
                                  protocol.pack_cmd_vel(0.25, -1.5))
    assert frame.hex() == GOLDEN_CMD_VEL_FRAME


def test_frame_roundtrip():
    addr = bytes.fromhex("246f28a1b2c3")
    payload = struct.pack("<Iffff", 1234, 1.0, 2.0, 0.0, -3.5)
    encoded = protocol.encode_frame(protocol.MSG_JOINT_STATE, 200, addr, payload, rssi=-61)
    assert encoded.endswith(b"\x00") and 0 not in encoded[:-1]
    frame = protocol.decode_frame(encoded[:-1])
    assert frame == protocol.Frame(protocol.MSG_JOINT_STATE, 200, addr, -61, payload)
    js = protocol.unpack_joint_state(frame.payload)
    assert (js.t_ms, js.left_position, js.right_velocity) == (1234, 1.0, -3.5)


def test_corrupt_frame_is_rejected():
    encoded = bytearray(protocol.encode_frame(protocol.MSG_HEARTBEAT, 1, b"\x01" * 6))
    encoded[3] ^= 0x40
    assert protocol.decode_frame(bytes(encoded[:-1])) is None
    assert protocol.decode_frame(b"") is None
    assert protocol.decode_frame(b"\x02\x01") is None


def test_parser_handles_split_and_noisy_input():
    addr = b"\x01\x02\x03\x04\x05\x06"
    good = [protocol.encode_frame(protocol.MSG_IMU, i, addr, bytes(28)) for i in range(5)]
    stream = b"ets Jun  8 2016 boot garbage\r\n\x00" + good[0] + good[1] \
        + b"\x07\x07\x07\x00" + good[2] + b"\x00\x00" + good[3] + good[4]
    parser = protocol.FrameParser()
    frames = []
    for i in range(0, len(stream), 7):          # arbitrary chunking
        frames += parser.feed(stream[i:i + 7])
    assert [f.seq for f in frames] == [0, 1, 2, 3, 4]
    assert parser.bad_frames == 2


def test_parser_discards_endless_garbage():
    parser = protocol.FrameParser()
    assert parser.feed(b"\x55" * 5000) == []
    ok = protocol.encode_frame(protocol.MSG_HEARTBEAT, 9, b"\x01" * 6)
    assert [f.seq for f in parser.feed(b"\x00" + ok)] == [9]


def test_payload_sizes_match_firmware_structs():
    assert len(protocol.pack_cmd_vel(0, 0)) == 8
    assert len(protocol.pack_pid_gains(0, 0, 0)) == 12
    assert protocol.unpack_joint_state(bytes(20)) is not None
    assert protocol.unpack_imu(bytes(28)) is not None
    assert protocol.unpack_status(bytes(8)) is not None
    assert protocol.unpack_dongle_info(bytes(5)) is not None
    assert protocol.unpack_imu(bytes(27)) is None


def test_status_flags():
    st = protocol.unpack_status(struct.pack("<IBBBb", 5000, 1, 2, 0x01, -55))
    assert (st.fw_version, st.imu_ok, st.owned, st.cmd_rssi) == ("1.2", True, False, -55)


def test_robot_id_matching():
    addr = bytes.fromhex("246f28a1b2c3")
    assert protocol.robot_id(addr) == "A1B2C3"
    assert protocol.format_mac(addr) == "24:6F:28:A1:B2:C3"
    for wanted in ("", "a1b2c3", "A1:B2:C3", "24:6f:28:a1:b2:c3", "C3"):
        assert protocol.matches_robot_id(addr, wanted)
    assert not protocol.matches_robot_id(addr, "A1B2C4")


GOLDEN_CMD_VEL_FRAME = "090107246f28a1b2c3010103803e0105c0bfd5d300"


def _video(msg_type, payload):
    return protocol.Frame(msg_type, 0, b"\x01" * 6, 0, payload)


def test_video_assembler():
    asm = protocol.VideoAssembler()
    jpeg = bytes(range(200)) * 3
    assert asm.feed(_video(protocol.MSG_VIDEO_DATA, b"\x01\x00abc")) is None   # no start yet
    assert asm.feed(_video(protocol.MSG_VIDEO_START, struct.pack("<HI", 7, len(jpeg)))) is None
    assert asm.feed(_video(protocol.MSG_VIDEO_DATA, struct.pack("<H", 7) + jpeg[:244])) is None
    assert asm.feed(_video(protocol.MSG_VIDEO_DATA, struct.pack("<H", 7) + jpeg[244:])) is None
    assert asm.feed(_video(protocol.MSG_VIDEO_END, struct.pack("<H", 7))) == jpeg
    assert asm.dropped == 0

    # Too short, wrong id and oversized pictures are dropped, and it recovers.
    asm.feed(_video(protocol.MSG_VIDEO_START, struct.pack("<HI", 8, 10)))
    asm.feed(_video(protocol.MSG_VIDEO_DATA, struct.pack("<H", 8) + b"12345"))
    assert asm.feed(_video(protocol.MSG_VIDEO_END, struct.pack("<H", 8))) is None
    asm.feed(_video(protocol.MSG_VIDEO_START, struct.pack("<HI", 9, 4)))
    assert asm.feed(_video(protocol.MSG_VIDEO_DATA, struct.pack("<H", 1) + b"abcd")) is None
    asm.feed(_video(protocol.MSG_VIDEO_START, struct.pack("<HI", 10, 10**7)))
    asm.feed(_video(protocol.MSG_VIDEO_START, struct.pack("<HI", 11, 2)))
    asm.feed(_video(protocol.MSG_VIDEO_DATA, struct.pack("<H", 11) + b"ok"))
    assert asm.feed(_video(protocol.MSG_VIDEO_END, struct.pack("<H", 11))) == b"ok"
    assert asm.dropped == 2
