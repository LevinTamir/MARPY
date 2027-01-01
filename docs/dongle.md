# USB Dongle

The MARPY dongle is a small ESP32 board that plugs into your PC and talks to the robot by radio. With it you do **not** need a WiFi network, a password in the firmware, your PC's IP address, a firewall rule or the micro-ROS agent.

<img src="images/fig_connection_options.svg" width="780" alt="The PC connects by USB to the dongle, which talks to the robot by direct radio"/>

This guide follows option A in the picture. If you have not decided between the dongle and WiFi yet, read [Choose Your Connection](connect.md) first.

> [!IMPORTANT]
> **Status: not yet tried on real hardware.** The dongle firmware, the robot's dongle build and the PC software are new. The protocol and the PC side pass automated tests against a simulated dongle, but nobody has run the radio link on real boards yet. Expect rough edges, and please [report](https://github.com/LevinTamir/MARPY/issues) how it behaves on yours.

## The whole process at a glance

```mermaid
flowchart LR
    a["1. Flash<br/>the dongle"] --> b["2. Flash<br/>the robot"]
    b --> c["3. Allow<br/>serial ports"]
    c --> d["4. Build the<br/>workspace"]
    d --> e["5. Pair<br/>(once)"]
    e --> f["6. Drive"]
    f -. "every time after" .-> g(["Plug in, switch on, launch"])
```

Steps 1 to 5 are done once. After that, using the robot is: plug in the dongle, switch on the robot, run one launch command.

## What you need

Complete these first:

- The robot is [assembled](assembly.md) and [wired](wiring.md).
- PlatformIO is installed, as described in [Firmware Setup, step 1](firmware-setup.md#1-install-platformio).
- The [PC Setup](ros2-setup.md) is complete. You do not need Docker for the dongle.

And one extra board for the dongle:

| Board | Build name | Notes |
|-------|-----------|-------|
| Seeed Studio XIAO ESP32-S3 | `dongle_xiao_s3` | Thumb-sized, USB-C, comes with a clip-on antenna, no soldering. Buy the plain version (not "Sense") without pre-soldered headers. About $7.50. |
| Waveshare ESP32-S3-GEEK, or a similar ESP32-S3 USB stick | `dongle_s3_stick` | Plugs straight into the PC like a flash drive, so it needs no cable. The firmware does not drive a status light on these boards. |
| ESP32-C3 SuperMini | `dongle_c3` | Cheapest (about $3), but its tiny antenna gives less range. |
| Any ESP32 dev board, like the one on the robot | `dongle_esp32` | Works if you have a spare one. It is just bigger. |

> [!NOTE]
> The project has not settled on one recommended dongle board yet. The XIAO ESP32-S3 and the Waveshare ESP32-S3-GEEK are being compared. All four builds above exist in the firmware.

You also need a USB **data** cable for the board, unless it plugs in directly. A 3D-printed case is optional.

## 1. Flash the dongle

Both the dongle firmware and the robot firmware live in the [marpy_firmware](https://github.com/LevinTamir/marpy_firmware) repository. One project builds several different firmwares, and you choose which with the `-e` option.

```bash
cd ~
git clone https://github.com/LevinTamir/marpy_firmware.git
cd ~/marpy_firmware
```

Plug **only the dongle board** into your PC. Then run the line for your board in a [PlatformIO terminal](firmware-setup.md#with-the-command-line):

```bash
pio run -e dongle_xiao_s3 -t upload    # Seeed XIAO ESP32-S3
pio run -e dongle_s3_stick -t upload   # Waveshare ESP32-S3-GEEK or similar stick
pio run -e dongle_c3 -t upload         # ESP32-C3 SuperMini
pio run -e dongle_esp32 -t upload      # spare ESP32 dev board
```

When it finishes you should see `SUCCESS`.

If you use the XIAO, clip its antenna onto the small round socket on the board before you use it.

> [!TIP]
> If the upload to a XIAO or a C3 SuperMini fails, put the board in upload mode by hand: hold its **BOOT** button, tap **RESET**, release BOOT, and run the command again.

## 2. Flash the robot

> [!CAUTION]
> Turn the robot's battery switch **off** before you plug in the USB cable. See the [Wiring Guide](wiring.md).

Unplug the dongle. Connect the robot's ESP32 with USB, then run:

```bash
pio run -e robot_dongle -t upload
pio device monitor -b 115200
```

You should see lines like these:

```
[Link] robot id A1B2C3 (MAC 24:6F:28:A1:B2:C3)
[Link] not paired yet: put the dongle in pairing mode and hold the robot next to it
```

Write down the **robot id**. It is the robot's name on the radio link, and you need it only if you ever use two robots with one dongle.

The robot is not paired with a dongle yet. That happens in step 5. There is no `wifi_config.h` file to fill in for this build.

Unplug the USB cable from the robot.

## 3. Allow your user to open serial ports

The PC talks to the dongle through a USB serial port. If you have not done this already during the firmware setup, run:

```bash
sudo usermod -aG dialout $USER
```

Then log out and log back in.

## 4. Build the workspace

If you built the workspace before the dongle software was added, update and build it again:

```bash
cd ~/marpy_ws
git pull
rosdep install --from-paths src --ignore-src -r -y
colcon build --symlink-install
source install/setup.bash
```

Check that the PC can see the dongle. Plug it in and run:

```bash
ros2 run marpy_dongle find_dongle
```

It should report the port the dongle is on, such as `/dev/ttyACM0`.

## 5. Pair the robot with the dongle

**Pairing** introduces the robot and the dongle to each other. You do it once. Both remember it, so afterwards they find each other every time they are switched on, with no network involved. [Pairing](pairing.md) explains what happens and covers every pairing situation.

1. Plug the dongle into the PC.
2. Switch the robot on.
3. Hold the robot **within about 20 cm** of the dongle.
4. Start MARPY:

   ```bash
   ros2 launch marpy_bringup marpy.launch.py
   ```

A brand-new dongle starts pairing by itself, so the first launch prints:

```
[marpy_dongle] This dongle has no robot yet.
[marpy_dongle] Pairing for 60 s: switch the robot on and hold it within about 20 cm of the dongle.
[marpy_dongle] Paired robot A1B2C3. It is remembered from now on.
[marpy_dongle] Robot link is up
```

RViz opens and shows the robot model.

## 6. Drive

For the first test, put the robot on a box so that its **wheels are off the ground**.

Open a second terminal and run:

```bash
ros2 run teleop_twist_keyboard teleop_twist_keyboard
```

Keep that terminal selected and hold a key to drive:

| Key | Action |
|-----|--------|
| `i` | Forward |
| `,` | Backward |
| `j` | Turn left |
| `l` | Turn right |
| `k` | Stop |
| `q` / `z` | Increase / decrease all speeds by 10% |

The robot stops about half a second after you release the key. On dongle boards with a status light (the XIAO, the C3 SuperMini and the ESP32 dev board), the light flickers while the dongle hears the robot. The USB stick boards have no status light, so watch the launch terminal for `Robot link is up` instead.

If a wheel turns the wrong way, see [Troubleshooting](troubleshooting.md#the-robot-is-connected-but-something-is-wrong).

## Every time after this

```bash
# Plug in the dongle and switch on the robot, then:

# Terminal 1
ros2 launch marpy_bringup marpy.launch.py

# Terminal 2
ros2 run teleop_twist_keyboard teleop_twist_keyboard
```

## One launch file for the real robot and the simulation

`marpy.launch.py` looks for a dongle and decides what to start:

```mermaid
flowchart TD
    launch(["ros2 launch marpy_bringup marpy.launch.py"]) --> q{"Is a dongle<br/>plugged in?"}
    q -- "Yes" --> real["Real robot through the dongle<br/>+ odometry + RViz"]
    q -- "No" --> sim["Gazebo simulation<br/>+ odometry + RViz"]
    real --> same(["Same topics either way:<br/>/cmd_vel  /joint_states  /imu  /odom"])
    sim --> same
```

Your own nodes see the same topics in both cases. You can write and test code against the simulation, then plug in the dongle and run the same code on the real robot.

You can also choose the mode yourself:

| Command | What starts |
|---------|-------------|
| `ros2 launch marpy_bringup marpy.launch.py mode:=sim` | The simulation, even if a dongle is plugged in |
| `ros2 launch marpy_bringup marpy.launch.py mode:=dongle` | The real robot through the dongle. Waits for the dongle to be plugged in. |
| `ros2 launch marpy_bringup marpy.launch.py mode:=wifi` | The real robot over WiFi. You start the micro-ROS agent yourself, as in [First Drive](first-drive.md). |

## Checking the link

```bash
ros2 run marpy_dongle find_dongle      # is a dongle plugged in, and on which port?
ros2 topic echo /diagnostics           # signal strength, packets per second, packet loss
ros2 topic hz /imu                     # should be close to 50 Hz
```

## Several robots in one room

Each kit keeps to itself. A robot only listens to the dongle it was paired with, and a dongle only passes on data from its own robots. Each dongle also picks one of three radio channels based on its serial number, so neighbouring kits usually do not share a channel. That makes the dongle a good fit for a classroom.

If you pair two robots with one dongle, choose which one to drive with its robot id:

```bash
ros2 launch marpy_bringup marpy.launch.py robot_id:=A1B2C3
```

## If something goes wrong

| Problem | What to do |
|---------|------------|
| `No MARPY dongle found` | Check that the cable carries data. Run `ls /dev/ttyACM* /dev/ttyUSB*` with the dongle plugged in. Make sure you did step 3 and logged out and in again. |
| The dongle is found, but it says `Waiting for a robot...` and nothing more | Check that the robot is switched on and flashed with the `robot_dongle` build, not the WiFi build. Check that it is paired with **this** dongle: run `ros2 run marpy_dongle pair` and hold the robot close. The robot and the dongle must be flashed from the same version of `marpy_firmware`. |
| Pairing never finds the robot | Hold the boards closer. Almost touching is fine. The robot's serial monitor should say `not paired yet`. If the robot is paired with another dongle that is plugged in nearby, unplug that dongle. |
| Driving is jerky, or `/diagnostics` shows a high `packet_loss_percent` | Move closer, or move away from a busy WiFi router. You can also change the radio channel: add `-DMARPY_DONGLE_CHANNEL=11` to the dongle's `build_flags` in `platformio.ini` and flash the dongle again. The robot finds the new channel by itself. |
| `stream error` warnings every two seconds in the launch terminal | They come from the WiFi camera bridge, which the launch file also starts. Add `camera:=false` to the launch command. |
| The simulation started, but you wanted the real robot | The dongle was not detected. Launch with `mode:=dongle` to see why. |

## How it works

You do not need this section to use the dongle. It is here because the dongle is a small, readable example of a real communication protocol.

```mermaid
flowchart LR
    subgraph PC["Your PC"]
        node["marpy_dongle node"]
        ros["ROS 2 topics"]
    end
    subgraph D["Dongle"]
        fw["Forwards packets<br/>both ways"]
    end
    subgraph R["Robot ESP32"]
        link["Radio link"]
        ctrl["Motor control,<br/>encoders, IMU"]
    end
    ros <--> node
    node <-->|"USB serial:<br/>COBS frames + CRC-16"| fw
    fw <-->|"ESP-NOW radio:<br/>small binary packets"| link
    link <--> ctrl
```

- **Radio.** The link uses [ESP-NOW](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/network/esp_now.html), a protocol from the maker of the ESP32. It uses the 2.4 GHz WiFi radio, but needs no network: packets of up to 250 bytes go straight from one ESP32 to another.
- **Packets.** Each packet starts with a 4-byte header (a marker byte, the protocol version, the message type and a counter), followed by a small block of binary data. An IMU reading is 28 bytes. With 50 IMU readings and 20 wheel readings per second, the whole link uses about 25 kbit/s.
- **Dongle.** It is deliberately simple. It passes every packet from its own paired devices to the PC over USB, together with the sender's address and the signal strength, and it transmits whatever the PC gives it. It knows nothing about wheels or IMUs.
- **Finding each other.** The dongle broadcasts a short beacon five times per second. A robot that stops hearing its dongle brakes, then searches the radio channels until it finds it again.
- **USB framing.** On the USB cable, each packet gets a CRC-16 checksum and is encoded with [COBS](https://en.wikipedia.org/wiki/Consistent_Overhead_Byte_Stuffing), with a zero byte between packets. That way the PC can always tell where a packet starts and whether it arrived intact.
- **PC.** The `marpy_dongle` node converts packets to ROS 2 messages and back, and stamps them with the PC's clock.
- **Safety.** The robot brakes if it receives no speed command for half a second, exactly as with WiFi.

The protocol is defined in one commented file, [`lib/marpy_link/marpy_link.h`](https://github.com/LevinTamir/marpy_firmware/blob/main/lib/marpy_link/marpy_link.h), and mirrored in Python in [`marpy_dongle/protocol.py`](../src/marpy_dongle/marpy_dongle/protocol.py).

## Next step

- [Learn ROS 2 with MARPY](learn.md): exercises to explore what you just built
- [Camera](camera.md): the optional camera can use the dongle too
