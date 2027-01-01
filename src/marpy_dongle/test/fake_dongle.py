"""A pretend dongle + robot on a pseudo-terminal, for tests without hardware.

It behaves like the real dongle firmware from the PC's point of view: it
answers HELLO, forwards "radio" packets from a fake robot to the PC, and
records everything the PC asks it to transmit.
"""

import os
import pty
import struct
import threading
import time
import tty

from marpy_dongle import protocol

DONGLE_MAC = bytes.fromhex("aabbcc000001")
ROBOT_MAC = bytes.fromhex("246f28a1b2c3")


class FakeDongle:
    def __init__(self, robot_mac=ROBOT_MAC, telemetry=True, paired=True):
        self._master, slave = pty.openpty()
        tty.setraw(slave)
        self.device = os.ttyname(slave)
        self._slave = slave
        self.robot_mac = robot_mac
        self.telemetry = telemetry
        self.paired = paired             # False = brand-new dongle, no robot yet
        self.pairing_requests = []       # seconds asked for in each PAIR_START
        self.forgets = 0
        self.sent_to_robot = []          # frames the PC asked us to transmit
        self._seq = 0
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def close(self):
        self._stop.set()
        self._thread.join(timeout=1.0)
        os.close(self._master)
        os.close(self._slave)

    def _write(self, msg_type, addr, payload, rssi=0, seq=None):
        if seq is None:
            self._seq = (self._seq + 1) & 0xFF
            seq = self._seq
        os.write(self._master, protocol.encode_frame(msg_type, seq, addr, payload, rssi))

    def send_picture(self, jpeg: bytes, frame_id=1, skip_chunk=None):
        """Send one camera picture the way the dongle firmware cuts it up."""
        self._write(protocol.MSG_VIDEO_START, DONGLE_MAC, struct.pack("<HI", frame_id, len(jpeg)))
        for index, start in enumerate(range(0, len(jpeg), 244)):
            if index == skip_chunk:
                continue
            self._write(protocol.MSG_VIDEO_DATA, DONGLE_MAC,
                        struct.pack("<H", frame_id) + jpeg[start:start + 244])
        self._write(protocol.MSG_VIDEO_END, DONGLE_MAC, struct.pack("<H", frame_id))

    def inject(self, raw: bytes):
        """Write arbitrary bytes to the PC (e.g. line noise)."""
        os.write(self._master, raw)

    def _run(self):
        os.set_blocking(self._master, False)
        parser = protocol.FrameParser()
        next_telemetry = time.monotonic()
        t_ms = 0
        while not self._stop.is_set():
            try:
                data = os.read(self._master, 1024)
            except BlockingIOError:
                data = b""
            for frame in parser.feed(data):
                if frame.type == protocol.MSG_HELLO:
                    self._write(protocol.MSG_DONGLE_INFO, DONGLE_MAC,
                                struct.pack("<BBBBB", protocol.LINK_VERSION, 1, 1, 6,
                                            1 if self.paired else 0),
                                seq=frame.seq)
                elif frame.type == protocol.MSG_PAIR_START:
                    self.pairing_requests.append(frame.payload[0])
                    if frame.payload[0] and not self.paired:
                        # A robot is "held close": it pairs straight away.
                        self.paired = True
                        self._write(protocol.MSG_PAIR_EVENT, self.robot_mac, b"\x01",
                                    rssi=-30, seq=0)
                elif frame.type == protocol.MSG_FORGET:
                    self.forgets += 1
                    self.paired = False
                elif frame.type < 0x70:
                    self.sent_to_robot.append(frame)
            if time.monotonic() >= next_telemetry:
                next_telemetry += 0.05
                if not (self.telemetry and self.paired):
                    continue
                t_ms += 50
                self._write(protocol.MSG_JOINT_STATE, self.robot_mac,
                            struct.pack("<Iffff", t_ms, 1.0, 2.0, 0.5, -0.5), rssi=-40)
                self._write(protocol.MSG_IMU, self.robot_mac,
                            struct.pack("<Iffffff", t_ms, 0.1, 0.2, 9.8, 0.01, 0.02, 0.03),
                            rssi=-40)
                self._write(protocol.MSG_STATUS, self.robot_mac,
                            struct.pack("<IBBBb", t_ms, 1, 0, 0x03, -42), rssi=-40)
            time.sleep(0.002)
