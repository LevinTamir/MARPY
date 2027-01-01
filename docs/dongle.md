# USB Dongle (drive MARPY without WiFi setup)

The MARPY dongle is a tiny ESP32 board that plugs into your PC. It talks to the robot directly by radio, so you do **not** need a WiFi router, a password in the firmware, your PC's IP address, a firewall rule or the micro-ROS agent.

```
 your PC                                            the robot
┌──────────────────────┐   USB   ┌────────┐  radio  ┌─────────────┐
│ ROS 2 + marpy_dongle ├─────────┤ dongle │ ))) ((( │ ESP32       │
│ /cmd_vel /joint_states│        └────────┘ ESP-NOW │ motors, IMU │
│ /imu  RViz  teleop   │                            └─────────────┘
└──────────────────────┘
```

On the PC you get exactly the same ROS 2 topics as with WiFi or the simulation. Unplug the dongle and the same launch command starts the Gazebo simulation instead.

> **Status:** the dongle firmware, the robot's dongle build and the PC bridge are new. The protocol and the PC side are covered by automated tests against a simulated dongle, but please report how it behaves on your hardware.

## What you need

| Part | Notes | Price |
|------|-------|-------|
| Seeed Studio XIAO ESP32-S3 | Recommended. Thumb-sized, USB-C, comes with a clip-on antenna, no soldering. Buy the plain version (not "Sense"), without pre-soldered headers. | about $7.50 |
| USB-C cable or USB-A to USB-C adapter | Must carry data, not just power. | |
| *(alternative)* ESP32-C3 SuperMini | Cheaper (about $3), but its tiny antenna gives noticeably less range. | |
| *(alternative)* any ESP32 dev board | The same kind of board the robot uses works as a dongle too, it is just bigger. | |

A 3D-printed case is optional.

## 1. Flash the dongle

Both firmwares live in the [marpy_firmware](https://github.com/LevinTamir/marpy_firmware) repository. Plug **only the dongle board** into your PC, then:

```bash
cd marpy_firmware
pio run -e dongle_xiao_s3 -t upload   # Seeed XIAO ESP32-S3
# or one of the alternatives:
pio run -e dongle_c3 -t upload        # ESP32-C3 SuperMini
pio run -e dongle_esp32 -t upload     # spare ESP32 dev board
```

Clip the antenna onto the XIAO's small round socket before use. If the upload to a XIAO or C3 SuperMini fails, hold its **BOOT** button, tap **RESET**, release BOOT, and try again.

## 2. Flash the robot

Unplug the dongle, connect the robot's ESP32 by USB, then:

```bash
pio run -e robot_dongle -t upload
pio device monitor -b 115200
```

You should see a line like this. Note the **robot id**; you only need it when several robots are switched on in the same room.

```
[Link] ESP-NOW ready on channel 1, robot id A1B2C3 (MAC 24:6F:28:A1:B2:C3)
```

There is no `wifi_config.h` to fill in for this build.

## 3. Let your user open serial ports (once)

```bash
sudo usermod -aG dialout $USER
```

Then log out and back in. (Skip this if you use the Docker setup.)

## 4. Drive

Plug the dongle into the PC, switch the robot on, and run:

```bash
cd ~/marpy_ws
colcon build --symlink-install
source install/setup.bash

ros2 launch marpy_bringup marpy.launch.py
```

In a second terminal:

```bash
ros2 run teleop_twist_keyboard teleop_twist_keyboard
```

The LED on the dongle flickers while it hears the robot.

### One launch file, real or simulated

`marpy.launch.py` checks whether a dongle is plugged in:

| Situation | What starts |
|-----------|-------------|
| Dongle plugged in | Real robot through the dongle, odometry, RViz |
| No dongle | Gazebo simulation (the robot's digital twin), odometry, RViz |

Your own nodes see the same `/cmd_vel`, `/joint_states`, `/imu` and `/odom` in both cases, so you can develop against the simulation and then plug in the dongle to run the same code on the real robot.

You can also force a mode:

```bash
ros2 launch marpy_bringup marpy.launch.py mode:=sim      # always simulate
ros2 launch marpy_bringup marpy.launch.py mode:=dongle   # real robot, wait for the dongle
ros2 launch marpy_bringup marpy.launch.py mode:=wifi     # real robot over WiFi + micro-ROS agent
```

## Several robots in one room

Robots broadcast their sensor data, and by default the PC uses the first robot it hears. In a classroom, tell it which one is yours:

```bash
ros2 launch marpy_bringup marpy.launch.py robot_id:=A1B2C3
```

The robot obeys only the first dongle that talks to it, until that dongle has been silent for three seconds. So a neighbour cannot drive your robot by accident while you are connected.

## Checking the link

```bash
ros2 run marpy_dongle find_dongle      # is a dongle plugged in, and on which port?
ros2 topic echo /diagnostics           # signal strength, packets per second, packet loss
ros2 topic hz /imu                     # should be close to 50 Hz
```

## Troubleshooting

| Problem | What to try |
|---------|-------------|
| `No MARPY dongle found` | Check the cable carries data. Run `ls /dev/ttyACM* /dev/ttyUSB*` with the dongle plugged in. Make sure you did step 3 and logged out and in again. |
| Dongle found, but `Waiting for a robot...` forever | Is the robot switched on and flashed with `robot_dongle` (not the WiFi build)? Were robot and dongle flashed from the same version of marpy_firmware? |
| Robot shows in RViz but will not move | Another PC may have connected to it first. Switch the robot off and on, and use `robot_id:=` if several robots are around. |
| Jerky driving or high `packet_loss_percent` | Move closer, or move away from a busy WiFi router. You can change the radio channel by adding `-DMARPY_LINK_CHANNEL=6` (or 11) to `build_flags` of **both** the robot and the dongle build in `platformio.ini`, then flashing both again. |
| It launched the simulation but I wanted the real robot | The dongle was not detected. Use `mode:=dongle` to see why. |

## How it works

You do not need this section to use the dongle, but it is a nice small example of a real communication protocol.

- **Radio:** [ESP-NOW](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/network/esp_now.html), Espressif's connection-less protocol on the 2.4 GHz WiFi radio. Packets of up to 250 bytes go straight from one ESP32 to another.
- **Packets:** each one starts with a 4-byte header (a magic byte, protocol version, message type and a counter) followed by a small binary struct. An IMU sample is 28 bytes. At 50 IMU and 20 wheel samples per second the whole link uses about 25 kbit/s.
- **Dongle:** deliberately simple. It forwards every valid packet it hears to the PC over USB, together with the sender's address and signal strength, and transmits whatever the PC hands it. It knows nothing about wheels or IMUs.
- **USB framing:** packets are wrapped with a CRC-16 checksum and [COBS](https://en.wikipedia.org/wiki/Consistent_Overhead_Byte_Stuffing) encoding, with a zero byte between frames, so the PC can always find where a frame starts.
- **PC:** the `marpy_dongle` node turns packets into ROS 2 messages and back, and stamps them with the PC's clock.
- **Safety:** the robot brakes if it receives no `/cmd_vel` for half a second, exactly as with WiFi.

The protocol is defined in one commented header, [`lib/marpy_link/marpy_link.h`](https://github.com/LevinTamir/marpy_firmware/blob/main/lib/marpy_link/marpy_link.h), and mirrored in Python in [`marpy_dongle/protocol.py`](../src/marpy_dongle/marpy_dongle/protocol.py).

### What about the camera?

The optional ESP32-CAM still uses ordinary WiFi. Video needs far more bandwidth than the dongle link is designed for, so the camera remains an opt-in extra that needs a WiFi network. Message types `0x30` to `0x3F` are reserved in the protocol in case a low-resolution video mode is added later.
