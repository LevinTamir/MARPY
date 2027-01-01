# Camera (Optional)

MARPY can carry an ESP32-CAM, a small camera board with its own WiFi. With it you can see live video from the robot in RViz, and use the pictures in your own ROS 2 nodes.

The robot works fully without the camera. Add it after you have completed the [First Drive](first-drive.md).

> [!NOTE]
> The camera support is experimental. Today the picture is small (240 x 176 pixels) and the frame rate depends a lot on the quality of your WiFi connection. This part of MARPY is being improved, so the setup described here may change.

## How it works

The camera does not use micro-ROS. Pictures are too large to send reliably that way from an ESP32, so the camera board acts as a tiny web server instead:

```mermaid
flowchart LR
    cam["ESP32-CAM"] -- "video stream over WiFi (HTTP)" --> bridge["marpy_cam_bridge node on your PC"]
    bridge -- "/camera/image_raw" --> rviz["RViz and your own nodes"]
```

1. The ESP32-CAM joins your WiFi and serves a video stream at `http://marpy-cam.local:81/stream`.
2. The `marpy_cam_bridge` node on your PC reads that stream and publishes each picture on the ROS 2 topic `/camera/image_raw`.

The camera is a second, separate ESP32. It is not connected to the drive controller.

## What you need

- An AI-Thinker ESP32-CAM with an OV2640 camera, and its USB programmer board (ESP32-CAM-MB). See the [Bill of Materials](bom.md).
- The printed camera mount and case from the [Bill of Materials](bom.md)
- PlatformIO, as installed in [Firmware Setup](firmware-setup.md#1-install-platformio)

## 1. Flash the camera firmware

The camera has its own firmware in a separate repository.

```bash
cd ~
git clone https://github.com/LevinTamir/marpy_cam_firmware.git
cd ~/marpy_cam_firmware
cp include/wifi_config.h.example include/wifi_config.h
```

Open `include/wifi_config.h` and enter the name and password of the same WiFi network the robot uses. The camera does not need your PC's IP address.

Plug the ESP32-CAM into its programmer board, connect that to your PC with a USB cable, then build and upload exactly as you did for the drive controller: open the `marpy_cam_firmware` folder in VS Code and click **Upload**.

The [marpy_cam_firmware README](https://github.com/LevinTamir/marpy_cam_firmware#readme) has the full details.

## 2. Test the camera in a browser

Leave the camera powered and open this address in a web browser on your PC:

```
http://marpy-cam.local:81/stream
```

You should see live video. This proves that the camera and your WiFi work, before ROS 2 is involved.

If the address cannot be found, open the serial monitor, press the reset button on the camera board, and look for the line `[WiFi] IP: ...`. Then use that address in place of `marpy-cam.local`, for example `http://192.168.1.60:81/stream`.

## 3. See the video in ROS 2

The real-robot launch file already starts the camera bridge:

```bash
ros2 launch marpy_bringup real.launch.py
```

The picture appears in the **Image** panel in RViz. In the terminal, the bridge reports its frame rate every five seconds, in a line that starts with `published` and ends with the frames per second.

You can also check from another terminal:

```bash
ros2 topic hz /camera/image_raw
```

### If your network cannot find `marpy-cam.local`

The bridge looks for the camera by the name `marpy-cam.local`. On networks where that name does not work, tell the bridge the camera's IP address. Open `src/marpy_bringup/launch/real.launch.py`, find the `stream_url` line, and replace the name with the address:

```python
"stream_url": "http://192.168.1.60:81/stream",
```

### If the picture is rotated

The bridge turns every picture by 90 degrees, to match how the camera sits in the printed mount. If your camera is mounted another way, add a `rotate_deg` line next to `stream_url` in `real.launch.py`. The allowed values are `0`, `90`, `180` and `270`:

```python
"rotate_deg": 0,
```

## Mounting and power

Print the camera mount and the case listed in the [Bill of Materials](bom.md) and attach them to the robot.

The ESP32-CAM needs a steady 5 V supply and draws short bursts of high current. A weak supply makes it restart in the middle of a stream.

## If something goes wrong

| Problem | What to do |
|---------|------------|
| `stream error` warnings every two seconds in the launch terminal | The bridge cannot reach the camera. Test the stream in a browser first (step 2). If you have no camera, ignore the warnings. |
| The browser shows the stream but RViz shows no image | Check that the **Image** display in RViz is ticked and that its topic is `/camera/image_raw`. |
| The video is slow or stutters | Move the robot closer to the WiFi router. The camera's antenna is weak. The [camera firmware README](https://github.com/LevinTamir/marpy_cam_firmware#fps-tuning) explains how to read the camera's timing log. |
| The camera restarts while streaming | The power supply is too weak. Use a good USB cable and a wall adapter, not a USB hub. |

More fixes are in the [camera firmware README](https://github.com/LevinTamir/marpy_cam_firmware#troubleshooting).
