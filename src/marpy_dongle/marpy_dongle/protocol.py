"""MARPY Link protocol, PC side.

This is the Python mirror of ``lib/marpy_link/marpy_link.h`` in the
marpy_firmware repository. That header is the reference and explains the
format in detail; keep the two files in sync.

Nothing in this file needs ROS or a serial port, so it can be unit-tested
and reused on its own.

A serial frame (what travels over USB between the dongle and the PC) is::

    type(1) seq(1) addr(6) rssi(1) payload(0..246) crc16(2, low byte first)

COBS-encoded so it contains no zero byte, followed by one 0x00 terminator.
"""

import binascii
import struct
from dataclasses import dataclass
from typing import List, Optional

LINK_VERSION = 1
SERIAL_BAUD = 921600
MAX_PAYLOAD = 246
HEADER_LEN = 9  # type + seq + addr[6] + rssi

# Message types (same numbers as the MARPY_MSG_* enum in marpy_link.h).
MSG_CMD_VEL = 0x01      # PC -> robot
MSG_PID_GAINS = 0x02    # PC -> robot
MSG_HEARTBEAT = 0x03    # PC -> robot
MSG_JOINT_STATE = 0x10  # robot -> PC
MSG_IMU = 0x11          # robot -> PC
MSG_STATUS = 0x12       # robot -> PC
MSG_VIDEO_START = 0x30  # dongle -> PC: uint16 frame id, uint32 JPEG length
MSG_VIDEO_DATA = 0x31   # dongle -> PC: uint16 frame id, JPEG bytes
MSG_VIDEO_END = 0x32    # dongle -> PC: uint16 frame id
MSG_HELLO = 0x70        # PC -> dongle
MSG_DONGLE_INFO = 0x71  # dongle -> PC
MSG_PAIR_START = 0x72   # PC -> dongle: 1 byte, seconds to stay in pairing mode
MSG_PAIR_EVENT = 0x73   # dongle -> PC: addr = newly paired device, 1 byte kind
MSG_FORGET = 0x74       # PC -> dongle: forget every paired device

DEVICE_KINDS = {1: "robot", 2: "camera"}

BROADCAST_ADDR = b"\xff" * 6

STATUS_FLAG_IMU_OK = 0x01
STATUS_FLAG_OWNED = 0x02

# Payload layouts. "<" means little-endian with no padding, "f" is a 32-bit
# float, "I" an unsigned 32-bit int, "B"/"b" an unsigned/signed byte.
_CMD_VEL = struct.Struct("<ff")
_PID_GAINS = struct.Struct("<fff")
_JOINT_STATE = struct.Struct("<Iffff")
_IMU = struct.Struct("<Iffffff")
_STATUS = struct.Struct("<IBBBb")
_DONGLE_INFO = struct.Struct("<BBBBB")


# --------------------------------------------------------------------------
# Framing: CRC + COBS
# --------------------------------------------------------------------------

def crc16(data: bytes) -> int:
    """CRC-16/CCITT-FALSE, the checksum at the end of every serial frame."""
    return binascii.crc_hqx(data, 0xFFFF)


def cobs_encode(data: bytes) -> bytes:
    """Rewrite ``data`` so that it contains no zero bytes.

    COBS (Consistent Overhead Byte Stuffing) replaces each zero with the
    distance to the next zero. That frees up 0x00 to be used as an
    unambiguous end-of-frame marker on the serial line.
    """
    out = bytearray()
    block = bytearray()
    for byte in data:
        if byte == 0:
            out.append(len(block) + 1)
            out += block
            block.clear()
        else:
            block.append(byte)
            if len(block) == 254:
                out.append(0xFF)
                out += block
                block.clear()
    out.append(len(block) + 1)
    out += block
    return bytes(out)


def cobs_decode(data: bytes) -> bytes:
    """Inverse of :func:`cobs_encode`. Raises ValueError on malformed input."""
    out = bytearray()
    i = 0
    n = len(data)
    while i < n:
        code = data[i]
        if code == 0:
            raise ValueError("zero byte inside COBS data")
        end = i + code
        if end > n:
            raise ValueError("COBS block runs past the end of the data")
        out += data[i + 1:end]
        i = end
        if code != 0xFF and i < n:
            out.append(0)
    return bytes(out)


@dataclass
class Frame:
    """One decoded serial frame."""

    type: int
    seq: int
    addr: bytes      # 6-byte MAC: the sender (dongle->PC) or destination (PC->dongle)
    rssi: int        # dBm, 0 = unknown
    payload: bytes


def encode_frame(msg_type: int, seq: int, addr: bytes, payload: bytes = b"",
                 rssi: int = 0) -> bytes:
    """Build the bytes to write to the serial port for one frame."""
    if len(addr) != 6:
        raise ValueError("addr must be 6 bytes")
    if len(payload) > MAX_PAYLOAD:
        raise ValueError("payload too long")
    raw = struct.pack("<BB6sb", msg_type, seq & 0xFF, addr, rssi) + payload
    raw += struct.pack("<H", crc16(raw))
    return cobs_encode(raw) + b"\x00"


def decode_frame(encoded: bytes) -> Optional[Frame]:
    """Decode the bytes between two 0x00 markers. Returns None if corrupt."""
    try:
        raw = cobs_decode(encoded)
    except ValueError:
        return None
    if len(raw) < HEADER_LEN + 2:
        return None
    body, (crc,) = raw[:-2], struct.unpack("<H", raw[-2:])
    if crc16(body) != crc:
        return None
    msg_type, seq, addr, rssi = struct.unpack("<BB6sb", body[:HEADER_LEN])
    return Frame(msg_type, seq, addr, rssi, body[HEADER_LEN:])


class FrameParser:
    """Turns a stream of serial bytes into frames.

    Feed it whatever the serial port returned, in chunks of any size; it
    remembers incomplete frames between calls. Corrupt frames are counted in
    ``bad_frames`` and skipped.
    """

    # Longest valid frame after COBS encoding (without the terminator).
    _MAX_ENCODED = HEADER_LEN + MAX_PAYLOAD + 2 + 2

    def __init__(self):
        self._buf = bytearray()
        self.bad_frames = 0

    def feed(self, data: bytes) -> List[Frame]:
        frames = []
        self._buf += data
        while True:
            end = self._buf.find(0)
            if end < 0:
                break
            chunk = bytes(self._buf[:end])
            del self._buf[:end + 1]
            if not chunk:
                continue
            frame = decode_frame(chunk)
            if frame is None:
                self.bad_frames += 1
            else:
                frames.append(frame)
        if len(self._buf) > self._MAX_ENCODED:
            # Not a frame (e.g. boot messages from the ESP32): throw it away.
            self._buf.clear()
            self.bad_frames += 1
        return frames


# --------------------------------------------------------------------------
# Payloads
# --------------------------------------------------------------------------

def pack_cmd_vel(linear_x: float, angular_z: float) -> bytes:
    return _CMD_VEL.pack(linear_x, angular_z)


def pack_pid_gains(kp: float, ki: float, kd: float) -> bytes:
    return _PID_GAINS.pack(kp, ki, kd)


@dataclass
class JointState:
    t_ms: int
    left_position: float    # rad
    right_position: float   # rad
    left_velocity: float    # rad/s
    right_velocity: float   # rad/s


@dataclass
class Imu:
    t_ms: int
    accel: tuple            # (x, y, z) in m/s^2
    gyro: tuple             # (x, y, z) in rad/s


@dataclass
class Status:
    uptime_ms: int
    fw_version: str
    imu_ok: bool
    owned: bool
    cmd_rssi: int           # how well the robot hears the dongle (dBm, 0 = unknown)


@dataclass
class DongleInfo:
    link_version: int
    fw_version: str
    channel: int
    paired_count: int       # devices this dongle has been paired with


def unpack_joint_state(payload: bytes) -> Optional[JointState]:
    if len(payload) != _JOINT_STATE.size:
        return None
    return JointState(*_JOINT_STATE.unpack(payload))


def unpack_imu(payload: bytes) -> Optional[Imu]:
    if len(payload) != _IMU.size:
        return None
    t_ms, ax, ay, az, gx, gy, gz = _IMU.unpack(payload)
    return Imu(t_ms, (ax, ay, az), (gx, gy, gz))


def unpack_status(payload: bytes) -> Optional[Status]:
    if len(payload) != _STATUS.size:
        return None
    uptime_ms, major, minor, flags, rssi = _STATUS.unpack(payload)
    return Status(uptime_ms, f"{major}.{minor}",
                  bool(flags & STATUS_FLAG_IMU_OK),
                  bool(flags & STATUS_FLAG_OWNED), rssi)


def unpack_dongle_info(payload: bytes) -> Optional[DongleInfo]:
    if len(payload) != _DONGLE_INFO.size:
        return None
    link_version, major, minor, channel, paired = _DONGLE_INFO.unpack(payload)
    return DongleInfo(link_version, f"{major}.{minor}", channel, paired)


def pack_pair_start(seconds: int) -> bytes:
    """Payload for MSG_PAIR_START. 0 leaves pairing mode."""
    return bytes([max(0, min(255, int(seconds)))])


def device_kind(payload: bytes) -> str:
    """Name of the device in a MSG_PAIR_EVENT payload ('robot', 'camera')."""
    return DEVICE_KINDS.get(payload[0], "device") if payload else "device"


# --------------------------------------------------------------------------
# Camera video
# --------------------------------------------------------------------------

class VideoAssembler:
    """Puts camera pictures back together.

    The dongle cuts every JPEG picture into small pieces (VIDEO_START, many
    VIDEO_DATA, VIDEO_END). Feed each video frame to :meth:`feed`; it returns
    the complete JPEG bytes when a picture is finished and None otherwise.
    A picture with a missing piece is dropped (counted in ``dropped``): the
    next one is only a moment away.
    """

    MAX_LENGTH = 100000

    def __init__(self):
        self._frame_id = None
        self._length = 0
        self._data = bytearray()
        self.dropped = 0

    def _abandon(self):
        if self._frame_id is not None:
            self.dropped += 1
        self._frame_id = None
        self._data = bytearray()

    def feed(self, frame: Frame) -> Optional[bytes]:
        payload = frame.payload
        if frame.type == MSG_VIDEO_START:
            self._abandon()                 # previous picture never finished
            if len(payload) != 6:
                return None
            frame_id, length = struct.unpack("<HI", payload)
            if 0 < length <= self.MAX_LENGTH:
                self._frame_id, self._length = frame_id, length
        elif frame.type == MSG_VIDEO_DATA:
            if self._frame_id is None or len(payload) < 2:
                return None
            if struct.unpack("<H", payload[:2])[0] != self._frame_id:
                self._abandon()
                return None
            self._data += payload[2:]
            if len(self._data) > self._length:
                self._abandon()
        elif frame.type == MSG_VIDEO_END:
            if self._frame_id is None or len(payload) != 2:
                return None
            complete = (struct.unpack("<H", payload)[0] == self._frame_id
                        and len(self._data) == self._length)
            if not complete:
                self._abandon()
                return None
            jpeg = bytes(self._data)
            self._frame_id = None
            self._data = bytearray()
            return jpeg
        return None


# --------------------------------------------------------------------------
# Addresses
# --------------------------------------------------------------------------

def format_mac(addr: bytes) -> str:
    """b'\\x24\\x6f...' -> '24:6F:...'"""
    return ":".join(f"{b:02X}" for b in addr)


def robot_id(addr: bytes) -> str:
    """Short robot name: the last three bytes of its MAC, e.g. 'A1B2C3'."""
    return addr[3:].hex().upper()


def matches_robot_id(addr: bytes, wanted: str) -> bool:
    """True if ``addr`` is the robot the user asked for.

    ``wanted`` may be a full MAC or just its ending, with or without colons,
    in any case ('a1b2c3', 'A1:B2:C3', '24:6F:28:A1:B2:C3'). Empty matches all.
    """
    want = wanted.replace(":", "").replace("-", "").strip().upper()
    return addr.hex().upper().endswith(want)
