# Camera (Optional)

MARPY can carry an ESP32-CAM, a small camera board with its own radio. With it you see live video from the robot in RViz, and you can use the pictures in your own ROS 2 nodes.

The robot works fully without the camera. Add it after you have driven the robot for the first time.

## How it works

The camera is a second, separate ESP32. It is not wired to the drive controller, apart from sharing its power. It sends its pictures to your PC in one of two ways, matching the [connection](connect.md) you chose for the robot:

```mermaid
flowchart LR
    cam["ESP32-CAM<br/>on the robot"]
    subgraph A["Option A: through the dongle"]
        dongle["USB dongle"] --> dnode["marpy_dongle node"]
    end
    subgraph B["Option B: over WiFi"]
        router["WiFi router"] --> bridge["marpy_cam_bridge node"]
    end
    cam -- "pictures over the<br/>dongle's private network" --> dongle
    cam -- "video stream<br/>(HTTP)" --> router
    dnode --> topic(["/camera/image_raw"])
    bridge --> topic
    topic --> rviz["RViz and<br/>your own nodes"]
```

Either way, the pictures arrive on the same ROS 2 topic, `/camera/image_raw`.

| | A: through the dongle | B: over WiFi |
|---|---|---|
| **Use it when** | The robot uses the [USB dongle](dongle.md) | The robot uses WiFi |
| **Setup** | Pair the camera with the dongle once | Type your WiFi name and password into the camera firmware |
| **Firmware build** | `esp32cam_dongle` | `esp32cam` (the default) |
| **Status** | New. Not yet tried on real hardware. | The original, tested way. Its recent speed improvements are not yet tried on real hardware. |

The picture is 320 x 240 pixels at up to 20 pictures per second. The real rate depends on the radio link.

## What you need

- An AI-Thinker ESP32-CAM with an OV2640 camera, and its USB programmer board (ESP32-CAM-MB). See the [Bill of Materials](bom.md).
- The printed camera mount and case from the [Bill of Materials](bom.md)
- PlatformIO, as installed in [Firmware Setup](firmware-setup.md#1-install-platformio)

## 1. Download the camera firmware

The camera has its own firmware in a separate repository.

```bash
cd ~
git clone https://github.com/LevinTamir/marpy_cam_firmware.git
cd ~/marpy_cam_firmware
```

Plug the ESP32-CAM into its programmer board and connect that to your PC with a USB cable. Then follow option A or option B.

## Option A: camera through the dongle

> [!IMPORTANT]
> **Status: not yet tried on real hardware.** The camera's dongle build and the dongle side that receives the video both compile, but neither has run on real boards yet.

### A1. Flash the dongle build

There is no settings file to create for this build.

```bash
pio run -e esp32cam_dongle -t upload
```

### A2. Pair the camera with the dongle

1. Plug the dongle into the PC and run:

   ```bash
   ros2 run marpy_dongle pair
   ```

2. Power the camera and hold it within about 20 cm of the dongle.
3. Watch the red light on the back of the camera board. It blinks while the camera looks for a dongle, and stays on when it is connected.

[Pairing](pairing.md#pairing-the-camera) explains the light and what to do when you change dongles.

### A3. See the video

Start MARPY as usual:

```bash
ros2 launch marpy_bringup marpy.launch.py
```

The picture appears in the **Image** panel in RViz. The `marpy_dongle` node publishes it on two topics:

| Topic | Content |
|-------|---------|
| `/camera/image_raw` | The picture, decoded and turned upright |
| `/camera/image_raw/compressed` | The original JPEG from the camera |

To see the frame rate, run `ros2 topic echo /diagnostics` and look for `camera_frames_per_second`. If the USB link cannot keep up, the camera skips pictures, so the video stays live at a lower rate.

## Option B: camera over WiFi

### B1. Enter your WiFi details and flash

```bash
cp include/wifi_config.h.example include/wifi_config.h
```

Open `include/wifi_config.h` and enter the name and password of the same WiFi network the robot uses. The camera does not need your PC's IP address. Then build and upload:

```bash
pio run -t upload
```

### B2. Test the camera in a browser

Leave the camera powered and open this address in a web browser on your PC:

```
http://marpy-cam.local:81/stream
```

You should see live video. This proves that the camera and your WiFi work, before ROS 2 is involved.

If the address cannot be found, open the serial monitor, press the reset button on the camera board, and look for the line `[WiFi] IP: ...`. Use that address in place of `marpy-cam.local`, for example `http://192.168.1.60:81/stream`.

### B3. See the video

The real-robot launch file starts the camera bridge:

```bash
ros2 launch marpy_bringup real.launch.py
```

The picture appears in the **Image** panel in RViz. In the terminal, the bridge reports its frame rate every five seconds, in a line that starts with `published`.

If your network cannot find `marpy-cam.local`, give the launch file the camera's address:

```bash
ros2 launch marpy_bringup real.launch.py stream_url:=http://192.168.1.60:81/stream
```

## Launching without a camera

The real-robot launch file expects a WiFi camera by default. If your robot has none, switch the camera bridge off, or it prints a warning every two seconds:

```bash
ros2 launch marpy_bringup real.launch.py camera:=false
```

## Mounting and power

Print the camera mount and the case listed in the [Bill of Materials](bom.md) and attach them to the robot.

The ESP32-CAM needs a steady 5 V supply and draws short bursts of high current. On the robot, feed its **5V** and **GND** pins from the buck converter's 5 V output, with short wires. A weak supply makes the camera restart in the middle of a stream.

> [!CAUTION]
> As with the drive controller, do not connect the camera to your PC by USB while it is also powered from the robot's battery.

## If the picture is rotated

The camera sits sideways in the printed mount, so the software turns every picture by 90 degrees. If your camera is mounted another way, change the `rotate_deg` setting. The allowed values are `0`, `90`, `180` and `270`.

- **Dongle:** it is a parameter of the `marpy_dongle` node.
- **WiFi:** it is a parameter of the `marpy_cam_bridge` node. Open `src/marpy_bringup/launch/real.launch.py`, find the `stream_url` line, and add a line next to it:

  ```python
  "rotate_deg": 0,
  ```

## If something goes wrong

| Problem | What to do |
|---------|------------|
| `stream error` warnings every two seconds in the launch terminal | The WiFi camera bridge cannot reach the camera. Test the stream in a browser first (step B2). If you have no camera, launch with `camera:=false`. |
| The browser shows the stream but RViz shows no image | Check that the **Image** display in RViz is ticked and that its topic is `/camera/image_raw`. |
| The video is slow or stutters | Move the robot closer to the router or the dongle. The camera's built-in antenna is weak. The [camera firmware README](https://github.com/LevinTamir/marpy_cam_firmware#fps-tuning) explains how to read the camera's timing log and how to fit an external antenna. |
| The camera restarts while streaming | The power supply is too weak. Use short wires from the buck converter, and check the batteries. |
| The camera's light keeps blinking in dongle mode | It has not found a dongle in pairing mode. See [Pairing](pairing.md#if-pairing-does-not-work). |

More fixes are in the [camera firmware README](https://github.com/LevinTamir/marpy_cam_firmware#troubleshooting).
