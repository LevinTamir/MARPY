"""Find the MARPY dongle on a USB port and exchange frames with it.

No ROS in here: this module only needs pyserial, so it can be used from a
plain Python script too::

    from marpy_dongle.serial_link import DongleLink, find_dongle
    link = DongleLink.open(find_dongle())

Run ``ros2 run marpy_dongle find_dongle`` to check whether a dongle is
plugged in.
"""

import sys
import time
from typing import List, Optional

import serial
from serial.tools import list_ports

from . import protocol

# USB vendor IDs of the chips found on ESP32 boards. Only ports with one of
# these are probed, so we never send bytes to an unrelated device (a 3D
# printer, a GPS, ...).
_ESP_USB_VENDORS = {
    0x303A: "Espressif native USB (ESP32-C3/S3)",
    0x10C4: "Silicon Labs CP210x",
    0x1A86: "WCH CH340/CH9102",
    0x0403: "FTDI",
}


class DongleLink:
    """An open serial connection to a dongle."""

    def __init__(self, port, info: protocol.DongleInfo, addr: bytes, name: str):
        self._port = port
        self._parser = protocol.FrameParser()
        self._seq = 0
        self.info = info    # what the dongle said about itself
        self.addr = addr    # the dongle's own MAC address
        self.name = name    # e.g. '/dev/ttyACM0'

    @classmethod
    def open(cls, device: str, timeout: float = 3.0) -> Optional["DongleLink"]:
        """Open ``device`` and check that a MARPY dongle answers.

        Returns None if the port cannot be opened or nothing answers within
        ``timeout`` seconds.
        """
        try:
            port = serial.Serial()
            port.port = device
            port.baudrate = protocol.SERIAL_BAUD
            port.timeout = 0.05
            port.write_timeout = 0.5
            # Many ESP32 boards reset when DTR/RTS toggle. Keep both low so
            # opening the port doesn't reboot the dongle.
            port.dtr = False
            port.rts = False
            port.open()
        except (serial.SerialException, OSError):
            return None
        link = cls._handshake(port, device, timeout)
        if link is None:
            port.close()
        return link

    @classmethod
    def _handshake(cls, port, name: str, timeout: float) -> Optional["DongleLink"]:
        """Send HELLO until the dongle replies with DONGLE_INFO."""
        parser = protocol.FrameParser()
        hello = protocol.encode_frame(protocol.MSG_HELLO, 0, protocol.BROADCAST_ADDR)
        deadline = time.monotonic() + timeout
        next_hello = 0.0
        try:
            while time.monotonic() < deadline:
                # Repeat the question: a board that did reset on open needs
                # about a second to boot before it can answer.
                if time.monotonic() >= next_hello:
                    port.write(b"\x00" + hello)
                    next_hello = time.monotonic() + 0.25
                for frame in parser.feed(port.read(256)):
                    if frame.type != protocol.MSG_DONGLE_INFO:
                        continue
                    info = protocol.unpack_dongle_info(frame.payload)
                    if info is not None:
                        return cls(port, info, frame.addr, name)
        except (serial.SerialException, OSError):
            pass
        return None

    def start_pairing(self, seconds: int = 60) -> None:
        """Put the dongle in pairing mode for ``seconds`` (0 stops it)."""
        self.send(protocol.MSG_PAIR_START, protocol.BROADCAST_ADDR,
                  protocol.pack_pair_start(seconds))

    def forget_devices(self) -> None:
        """Make the dongle forget every device it was paired with."""
        self.send(protocol.MSG_FORGET, protocol.BROADCAST_ADDR)
        self.info.paired_count = 0

    def send(self, msg_type: int, dest: bytes, payload: bytes = b"") -> None:
        """Send one message to the robot with MAC address ``dest``.

        Raises serial.SerialException (or OSError) if the dongle was unplugged.
        """
        self._seq = (self._seq + 1) & 0xFF
        self._port.write(protocol.encode_frame(msg_type, self._seq, dest, payload))

    def receive(self) -> List[protocol.Frame]:
        """Return every frame that arrived since the last call (may be empty).

        Never waits. Raises serial.SerialException (or OSError) if the dongle
        was unplugged.
        """
        waiting = self._port.in_waiting
        if not waiting:
            return []
        return self._parser.feed(self._port.read(waiting))

    @property
    def bad_frames(self) -> int:
        """Number of corrupt frames seen on the USB link so far."""
        return self._parser.bad_frames

    def close(self) -> None:
        try:
            self._port.close()
        except (serial.SerialException, OSError):
            pass


def candidate_ports() -> List[str]:
    """Serial ports that could be a dongle, most likely first."""
    ports = [p for p in list_ports.comports() if p.vid in _ESP_USB_VENDORS]
    # Native-USB ESP32s (the recommended C3 dongle) first.
    ports.sort(key=lambda p: (p.vid != 0x303A, p.device))
    return [p.device for p in ports]


def find_dongle(timeout_per_port: float = 3.0) -> Optional[str]:
    """Return the device name of the first port a dongle answers on, or None."""
    for device in candidate_ports():
        link = DongleLink.open(device, timeout_per_port)
        if link is not None:
            link.close()
            return device
    return None


def main() -> int:
    """Command line check: ``ros2 run marpy_dongle find_dongle``."""
    candidates = candidate_ports()
    if not candidates:
        print("No ESP32-style USB serial ports found. Is the dongle plugged in?")
        return 1
    for device in candidates:
        link = DongleLink.open(device)
        if link is None:
            print(f"{device}: no MARPY dongle answered "
                  "(not a dongle, busy, or no permission: see docs/dongle.md)")
            continue
        print(f"{device}: MARPY dongle {protocol.format_mac(link.addr)}, "
              f"firmware {link.info.fw_version}, "
              f"link protocol v{link.info.link_version}, "
              f"WiFi channel {link.info.channel}, "
              f"{link.info.paired_count} paired device(s)")
        link.close()
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
