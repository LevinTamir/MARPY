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

> **Status:** the dongle firmware, the robot's dongle build and the PC bridge are new and have not been tried on real hardware yet. The protocol and the PC side are covered by automated tests against a simulated dongle. Please report how it behaves on your boards.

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

You should see lines like these. A new robot is not paired with any dongle yet; that happens in step 4.

```
[Link] robot id A1B2C3 (MAC 24:6F:28:A1:B2:C3)
[Link] not paired yet: put the dongle in pairing mode and hold the robot next to it
```

There is no `wifi_config.h` to fill in for this build.

## 3. Let your user open serial ports (once)

```bash
sudo usermod -aG dialout $USER
```

Then log out and back in. (Skip this if you use the Docker setup.)

## 4. Pair and drive

Pairing introduces the robot and the dongle to each other. You do it **once**. Both remember it, so afterwards they find each other on every power-up, wherever you are, with no WiFi network involved.

Plug the dongle into the PC, switch the robot on, **hold the robot within about 20 cm of the dongle**, and run:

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

A brand-new dongle starts pairing by itself, so the first launch prints:

```
[marpy_dongle] This dongle has no robot yet.
[marpy_dongle] Pairing for 60 s: switch the robot on and hold it within about 20 cm of the dongle.
[marpy_dongle] Paired robot A1B2C3. It is remembered from now on.
[marpy_dongle] Robot link is up
```

From then on just plug in, switch on, and launch. The LED on the dongle flickers while it hears the robot.

### Pairing again

| When | What to do |
|------|------------|
| You replaced the robot's ESP32 (or added a second robot) | `ros2 run marpy_dongle pair` with the launch file stopped, or `ros2 service call /marpy_dongle/pair std_srvs/srv/Trigger` while it runs. Hold the new board close to the dongle. |
| You replaced the dongle | Nothing special: a new dongle starts pairing on first launch. The robot accepts a new dongle once it has not heard its old one for ten seconds. |
| You want the dongle to forget old boards | `ros2 run marpy_dongle pair --forget` |

Pairing only works at very short range and only while you asked for it, so nobody else's robot gets paired by accident.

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

Each kit keeps to itself: a robot only listens to the dongle it was paired with, and a dongle only passes on data from its own robots. Every dongle also picks one of three WiFi channels from its serial number, so neighbouring kits usually do not share a channel.

If you pair two robots with one dongle, choose which one to drive:

```bash
ros2 launch marpy_bringup marpy.launch.py robot_id:=A1B2C3
```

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
| Dongle found, but `Waiting for a robot...` forever | Is the robot switched on and flashed with `robot_dongle` (not the WiFi build)? Is it paired with **this** dongle? Run `ros2 run marpy_dongle pair` and hold it close. Were robot and dongle flashed from the same version of marpy_firmware? |
| Pairing never finds the robot | Hold it closer (the boards almost touching is fine) and check the robot's serial monitor says `not paired yet`. If it is paired with another dongle that is switched on nearby, unplug that dongle. |
| Jerky driving or high `packet_loss_percent` | Move closer, or move away from a busy WiFi router. You can force another radio channel by adding `-DMARPY_DONGLE_CHANNEL=11` to the dongle's `build_flags` in `platformio.ini` and flashing the dongle again. The robot finds the new channel by itself. |
| It launched the simulation but I wanted the real robot | The dongle was not detected. Use `mode:=dongle` to see why. |

## How it works

You do not need this section to use the dongle, but it is a nice small example of a real communication protocol.

- **Radio:** [ESP-NOW](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/network/esp_now.html), Espressif's connection-less protocol on the 2.4 GHz WiFi radio. Packets of up to 250 bytes go straight from one ESP32 to another.
- **Packets:** each one starts with a 4-byte header (a magic byte, protocol version, message type and a counter) followed by a small binary struct. An IMU sample is 28 bytes. At 50 IMU and 20 wheel samples per second the whole link uses about 25 kbit/s.
- **Dongle:** deliberately simple. It forwards every packet from its own paired devices to the PC over USB, together with the sender's address and signal strength, and transmits whatever the PC hands it. It knows nothing about wheels or IMUs.
- **Pairing and finding each other:** an unpaired robot hops over the WiFi channels asking to be paired. A dongle in pairing mode answers only a strong (very close) request, and both store each other's address in flash. The dongle then broadcasts a short beacon five times a second; a robot that stops hearing it brakes and hops channels until it finds it again.
- **USB framing:** packets are wrapped with a CRC-16 checksum and [COBS](https://en.wikipedia.org/wiki/Consistent_Overhead_Byte_Stuffing) encoding, with a zero byte between frames, so the PC can always find where a frame starts.
- **PC:** the `marpy_dongle` node turns packets into ROS 2 messages and back, and stamps them with the PC's clock.
- **Safety:** the robot brakes if it receives no `/cmd_vel` for half a second, exactly as with WiFi.

The protocol is defined in one commented header, [`lib/marpy_link/marpy_link.h`](https://github.com/LevinTamir/marpy_firmware/blob/main/lib/marpy_link/marpy_link.h), and mirrored in Python in [`marpy_dongle/protocol.py`](../src/marpy_dongle/marpy_dongle/protocol.py).

## Camera through the dongle

The optional ESP32-CAM can send its video through the dongle too, so it needs no WiFi setup either. The dongle hosts a small hidden WiFi network of its own; the camera joins it and sends JPEG pictures, and the dongle passes them to the PC over the same USB link.

1. Flash the camera with its dongle build (see the [marpy_cam_firmware](https://github.com/LevinTamir/marpy_cam_firmware) README).
2. Pair it like the robot: `ros2 run marpy_dongle pair`, with the camera switched on and held next to the dongle.
3. Launch as usual. The pictures appear on `/camera/image_raw` (decoded and turned upright, needs OpenCV) and `/camera/image_raw/compressed` (the original JPEG).

The camera is mounted sideways on MARPY, so the image is rotated by 90 degrees by default. Change it with the `rotate_deg` parameter of the `marpy_dongle` node (0, 90, 180 or 270).

`ros2 topic echo /diagnostics` shows `camera_frames_per_second`. If the USB link cannot keep up, the camera automatically skips pictures instead of falling behind, so the video stays live at a lower frame rate.

The camera's ordinary WiFi build (MJPEG over HTTP) still exists for people who prefer their home network.
