# Firmware Setup (WiFi)

The **firmware** is the program that runs on the robot's ESP32. In this guide you copy it onto the ESP32, which is called **flashing**. Complete the [Assembly](assembly.md) and [Wiring](wiring.md) first.

This guide is for the **WiFi** connection. If you use the USB dongle, follow the [USB Dongle guide](dongle.md) instead. You still need step 1 of this page to install PlatformIO. Not sure which? See [Choose Your Connection](connect.md).

> [!CAUTION]
> **Turn the robot's battery switch OFF before you plug in the USB cable.** With both connected, battery power can flow back into your PC's USB port and damage it. See the [Wiring Guide](wiring.md).

## Which firmware goes where?

MARPY has up to three boards, and each gets its own firmware. The drive controller and the dongle are built from the same project, [marpy_firmware](https://github.com/LevinTamir/marpy_firmware), with different build names.

```mermaid
flowchart TD
    q{"Which board are<br/>you flashing?"}
    q -- "Robot ESP32" --> c{"Which connection?"}
    c -- "WiFi (this guide)" --> w["marpy_firmware<br/>pio run -t upload"]
    c -- "USB dongle" --> rd["marpy_firmware<br/>pio run -e robot_dongle -t upload"]
    q -- "Dongle board" --> d["marpy_firmware<br/>pio run -e dongle_... -t upload"]
    q -- "Camera (optional)" --> cam["marpy_cam_firmware<br/>see the Camera guide"]
```

| Board | Guide |
|-------|-------|
| Robot ESP32, WiFi | This page |
| Robot ESP32 and dongle board, USB dongle | [USB Dongle](dongle.md) |
| ESP32-CAM | [Camera](camera.md) |

## What you need

- A PC running Ubuntu 24.04
- A micro-USB **data** cable. Some cheap cables only carry power and will not work.
- The name and password of your 2.4 GHz WiFi network. The ESP32 cannot use 5 GHz networks.

## 1. Install PlatformIO

[PlatformIO](https://platformio.org/) is the tool that builds the firmware and flashes it. Think of it as a smarter replacement for the Arduino IDE: it downloads the right compiler and libraries for the board by itself. The easiest way to use it is as an extension for the VS Code editor.

1. Install a few tools that the build needs:

   ```bash
   sudo apt install git cmake python3-pip python3-venv
   ```

2. Install [VS Code](https://code.visualstudio.com/) if you do not have it.
3. Open VS Code and go to the Extensions tab (`Ctrl+Shift+X`).
4. Search for **PlatformIO IDE** and install it.
5. Wait for it to finish setting up. It downloads tools in the background, which can take a few minutes the first time. When it is ready, a PlatformIO icon (an alien head) appears in the left sidebar.

Then allow your user to use USB serial ports:

```bash
sudo usermod -aG dialout $USER
```

Log out and log back in for this to take effect.

## 2. Download the firmware

```bash
cd ~
git clone https://github.com/LevinTamir/marpy_firmware.git
cd ~/marpy_firmware
```

## 3. Enter your WiFi details and your PC's IP address

The ESP32 needs three things: the WiFi network name, its password, and the IP address of your PC, where the [micro-ROS agent](concepts.md#micro-ros-and-the-agent) runs.

Create your own settings file from the template:

```bash
cp include/wifi_config.h.example include/wifi_config.h
```

Open `include/wifi_config.h` in VS Code and replace the example values:

```cpp
static char WIFI_SSID[] = "YOUR_WIFI_SSID";        // your WiFi network name
static char WIFI_PSK[]  = "YOUR_WIFI_PASSWORD";    // your WiFi password
IPAddress AGENT_IP(192, 168, 1, 100);              // your PC's IP address
uint16_t AGENT_PORT = 8888;                        // leave this as it is
```

> [!IMPORTANT]
> The IP address is written with **commas**, not dots. The address `192.168.1.42` becomes `AGENT_IP(192, 168, 1, 42)`.

This file stays on your PC. Git ignores it, so your password is never uploaded to GitHub.

### Finding your details

Connect your PC to the WiFi network the robot will use, then run:

```bash
echo "WiFi name: $(nmcli -t -f active,ssid dev wifi | grep '^yes' | cut -d: -f2)"
echo "PC IP:     $(hostname -I | awk '{print $1}')"
```

You can also find both in **Settings > Wi-Fi**: click the gear icon next to your network. The IPv4 address is your PC's IP.

If you forgot the WiFi password, this shows the saved one:

```bash
nmcli -s -g 802-11-wireless-security.psk connection show "YOUR_WIFI_NAME"
```

> [!NOTE]
> Your PC's IP address can change, for example when you join another network. When it does, update `wifi_config.h` and flash again.

## 4. Build and flash

Make sure the battery switch is **off**, then connect the ESP32 to your PC with the USB cable.

### With VS Code (recommended)

1. Open the firmware folder: **File > Open Folder** and choose `marpy_firmware`.
2. Wait for PlatformIO to finish loading the project.
3. Click the **Upload** button, the right-pointing arrow in the status bar at the bottom of the window.
4. Wait for the build and the upload. When it is done, the terminal panel shows `SUCCESS`.

The first build takes several minutes, because PlatformIO downloads and builds the micro-ROS library. Later builds are much faster.

### With the command line

If you installed PlatformIO through VS Code, the `pio` command only works in a PlatformIO terminal. Open one with the terminal icon in the status bar at the bottom of VS Code (its tooltip says **PlatformIO: New Terminal**). Then run, from the `marpy_firmware` folder:

```bash
pio run --target upload
```

## 5. Check that it works

The ESP32 prints status messages over USB. To read them, click the **Serial Monitor** button (the plug icon) in the bottom bar of VS Code, or run:

```bash
pio device monitor
```

Then press the **EN** button on the ESP32 to restart it. You should see:

```
[WiFi] IP: 192.168.1.57
[micro-ROS] waiting for agent...
```

The first line means the ESP32 joined your WiFi. The second means it is now looking for the micro-ROS agent on your PC. The agent is not running yet, so the ESP32 waits here. That is the expected result for this guide.

Once the agent is running, which you will do in [First Drive](first-drive.md), the output continues:

```
[micro-ROS] agent found
[micro-ROS] time synced with agent
[IMU] MPU6050 ready
[Setup] Ready: sub /cmd_vel /pid_gains, pub /joint_states /imu
```

Unplug the USB cable when you are done.

## If something goes wrong

| Problem | What to do |
|---------|------------|
| Upload fails with `Permission denied` on `/dev/ttyUSB0` | Run `sudo usermod -aG dialout $USER`, then log out and back in. |
| Upload fails because `/dev/ttyUSB0` does not exist | Try another USB cable, since some only carry power. Run `ls /dev/ttyUSB*` to see whether the board shows up. If it appears under another name, change `upload_port` and `monitor_port` in `platformio.ini`. |
| Upload stays on `Connecting....` | Hold the **BOOT** button on the ESP32 until the upload starts. |
| Nothing is printed, then `[WiFi] connect failed` after 30 seconds | The WiFi name or password is wrong, or the network is 5 GHz only. Fix `wifi_config.h` and flash again. |
| It stays on `waiting for agent...` even though the agent is running | `AGENT_IP` is not your PC's current address, or a firewall blocks the port. See [Troubleshooting](troubleshooting.md#the-robot-does-not-connect-to-the-agent). |
| `[IMU] MPU6050 init FAILED` | Check the IMU wiring in the [Wiring Guide](wiring.md#step-5-imu-wiring-mpu6050). The robot still drives without the IMU. |

More fixes are in [Troubleshooting](troubleshooting.md).

## Optional: Python autocomplete in VS Code

The firmware repository's `.vscode/settings.json` refers to an environment variable named `MARPY_WS`, so that VS Code can find the ROS 2 message types when you edit Python nodes. If you want that, point it at your workspace:

```bash
echo 'export MARPY_WS=~/marpy_ws' >> ~/.bashrc
```

It has no effect on building or flashing.

## Next step

Continue to [First Drive](first-drive.md). If you have not prepared your PC yet, do the [PC Setup](ros2-setup.md) first.
