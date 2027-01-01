"""Pair a robot or camera with the dongle, without ROS running.

  ros2 run marpy_dongle pair            # pair a new board
  ros2 run marpy_dongle pair --forget   # forget all boards first

Pairing is needed once per board. Stop `marpy.launch.py` first: only one
program can use the dongle at a time. (While the launch file is running you
can instead call the /marpy_dongle/pair service.)
"""

import argparse
import sys
import time

from . import protocol
from .serial_link import DongleLink, find_dongle

PAIRING_SECONDS = 60


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", default="", help="dongle serial device (default: auto)")
    parser.add_argument("--forget", action="store_true",
                        help="forget every paired board before pairing")
    args = parser.parse_args()

    device = args.port or find_dongle()
    link = DongleLink.open(device) if device else None
    if link is None:
        print("No MARPY dongle found. Is it plugged in, and is the launch file stopped?")
        return 1

    if args.forget:
        link.forget_devices()
        print("Dongle forgot all paired boards.")

    link.start_pairing(PAIRING_SECONDS)
    print(f"Pairing for {PAIRING_SECONDS} s. Switch the robot (or camera) on and hold it "
          "within about 20 cm of the dongle. Press Ctrl+C when done.")
    paired = 0
    deadline = time.monotonic() + PAIRING_SECONDS
    try:
        while time.monotonic() < deadline:
            for frame in link.receive():
                if frame.type == protocol.MSG_PAIR_EVENT:
                    paired += 1
                    print(f"  Paired {protocol.device_kind(frame.payload)} "
                          f"{protocol.robot_id(frame.addr)} "
                          f"(MAC {protocol.format_mac(frame.addr)})")
            time.sleep(0.02)
    except KeyboardInterrupt:
        pass
    try:
        link.start_pairing(0)
    except OSError:
        pass
    link.close()
    print(f"Done: {paired} board(s) paired." if paired else
          "No board paired. Is it switched on, flashed with the dongle build, and close enough?")
    return 0 if paired else 1


if __name__ == "__main__":
    sys.exit(main())
