# Troubleshooting

Find the heading that matches what you see. If your problem is not listed, [open an issue](https://github.com/LevinTamir/MARPY/issues) and describe what you did, what you expected and what happened. That helps the next person too.

## Where is the problem?

Follow the chart from the top to find the part that fails, then go to that section.

```mermaid
flowchart TD
    start(["The robot does not respond"]) --> p{"Does the ESP32 have power?<br/>(a light is on)"}
    p -- "No" --> power["Check the battery switch, the batteries<br/>and the buck converter (5 V)"]
    p -- "Yes" --> t{"Does 'ros2 topic list'<br/>show /joint_states?"}
    t -- "No" --> conn{"Which connection?"}
    conn -- "USB dongle" --> dg["See the USB Dongle guide:<br/>If something goes wrong"]
    conn -- "WiFi" --> ag["See: The robot does not<br/>connect to the agent"]
    t -- "Yes" --> e{"Does 'ros2 topic echo /joint_states'<br/>print messages?"}
    e -- "No" --> shm["See: The robot is connected<br/>but something is wrong"]
    e -- "Yes" --> m{"Do the wheels turn when<br/>you hold a teleop key?"}
    m -- "No" --> wiring["Check the motor wiring<br/>and the batteries"]
    m -- "Yes, but wrong" --> dir["See: The robot is connected<br/>but something is wrong"]
```

## First checks

Check these first:

1. **The terminal has not sourced the workspace.** Run `source ~/marpy_ws/install/setup.bash`.
2. **The batteries are low.** Weak batteries cause restarts, slow motors and radio dropouts.
3. **The robot has the wrong firmware build for your connection.** The WiFi build and the dongle build are different. See [Firmware Setup](firmware-setup.md#which-firmware-goes-where).

On WiFi, also check:

4. **The PC and the robot are on different WiFi networks**, or the network is 5 GHz only.
5. **The PC's IP address changed** since you flashed the firmware. Compare `hostname -I` with `AGENT_IP` in `wifi_config.h`.
6. **The micro-ROS agent is not running**, or it was restarted after the robot was switched on. Press **EN** on the ESP32.

## Building the workspace

| Problem | What to do |
|---------|------------|
| `ros2: command not found` | ROS 2 is not sourced. Run `source /opt/ros/jazzy/setup.bash`, and see [PC Setup, step 2](ros2-setup.md#2-make-ros-2-available-in-every-terminal). |
| `colcon: command not found` | Install the development tools: `sudo apt install ros-dev-tools`. |
| `Package 'marpy_bringup' not found` | The workspace is not built or not sourced. Run `colcon build --symlink-install` in `~/marpy_ws`, then `source ~/marpy_ws/install/setup.bash`. |
| `rosdep` reports that it cannot find a package | Run `sudo apt update` and `rosdep update`, then try again. |
| `ModuleNotFoundError: No module named 'requests'` or `'cv2'` when launching | The dependencies are not installed. Run the `rosdep install` command from [PC Setup, step 4](ros2-setup.md#4-install-the-packages-marpy-depends-on). |

## Flashing the firmware

| Problem | What to do |
|---------|------------|
| `Permission denied` on `/dev/ttyUSB0` | Run `sudo usermod -aG dialout $USER`, then log out and back in. |
| `/dev/ttyUSB0` does not exist | Try another USB cable, since some only carry power. Run `ls /dev/ttyUSB*` with the board plugged in. If it shows another name, change `upload_port` and `monitor_port` in `platformio.ini`. |
| The port appears for a moment and then disappears | On Ubuntu, a program called `brltty` can take over the USB chip used on many ESP32 boards. If you do not use a braille display, remove it with `sudo apt remove brltty` and plug the board in again. |
| Upload stays on `Connecting....` | Hold the **BOOT** button on the ESP32 until the upload starts. |
| The build fails while building the micro-ROS library | Install the tools it needs: `sudo apt install git cmake python3-pip`. Then delete the `.pio` folder inside `marpy_firmware` and build again. |
| `pio: command not found` | Use a PlatformIO terminal inside VS Code. See [Firmware Setup](firmware-setup.md#with-the-command-line). |
| `wifi_config.h: No such file or directory` | You skipped copying the template. See [Firmware Setup, step 3](firmware-setup.md#3-enter-your-wifi-details-and-your-pcs-ip-address). |

## The robot does not connect through the dongle

See [USB Dongle: If something goes wrong](dongle.md#if-something-goes-wrong) and [Pairing: If pairing does not work](pairing.md#if-pairing-does-not-work).

## The robot does not connect to the agent

This section is for the WiFi connection. The agent terminal stays quiet after you switch on the robot, or `ros2 topic list` does not show `/joint_states`.

Work through these in order:

1. **Restart the ESP32.** Press its **EN** button. The firmware connects to the agent only once, when it starts. If the agent was restarted since then, the ESP32 has to restart too.
2. **Read what the ESP32 says.** Switch the battery off, connect USB, open the serial monitor and press **EN**.

   | The serial monitor shows | Meaning |
   |--------------------------|---------|
   | Nothing, then `[WiFi] connect failed` after 30 seconds | The ESP32 cannot join the WiFi. Check the name and password in `wifi_config.h`, and that the network is 2.4 GHz. |
   | `[WiFi] IP: ...` then `[micro-ROS] waiting for agent...` and nothing more | The ESP32 is on the WiFi but cannot reach the agent. Continue with the steps below. |
   | `[Setup] Ready: ...` | The ESP32 is connected. The problem is on the PC side. See [the next section](#the-robot-is-connected-but-something-is-wrong). |

3. **Check the PC's IP address.** Run `hostname -I` on the PC. The first address must match `AGENT_IP` in `wifi_config.h`. If not, correct the file and flash again.
4. **Check that both are on the same network.** The first three numbers of the ESP32's IP address (from the serial monitor) and the PC's are normally the same, for example `192.168.1`.
5. **Check the firewall.** Run `sudo ufw status`. If it says `active`, allow the agent port with `sudo ufw allow 8888/udp`.
6. **Check for network isolation.** Guest networks and some public or office networks stop devices from talking to each other. Use a home network or a phone hotspot.

## The robot is connected but something is wrong

| Problem | What to do |
|---------|------------|
| `ros2 topic list` shows `/joint_states`, but `ros2 topic echo /joint_states` prints nothing | Data is not getting from the agent's container to your PC. Stop the agent and start it with shared memory access: `docker run -it --rm --net=host -v /dev/shm:/dev/shm microros/micro-ros-agent:jazzy udp4 --port 8888 -v6`. Then press **EN** on the ESP32. |
| `ros2 topic list` does not show the robot's topics although the agent shows a connection | Check that `ROS_DOMAIN_ID` is not set to something other than 0 (`printenv ROS_DOMAIN_ID` should print nothing or `0`), and that `ROS_LOCALHOST_ONLY` is not set. |
| The motors do not turn | Check the [Wiring Guide](wiring.md). The usual causes are the ENA/ENB jumpers still being on the L298N, a missing common ground, or swapped IN1/IN2 wires. Also check the batteries. |
| The robot moves for a moment and stops | This is the safety stop. The firmware halts the motors when no command arrives for half a second. Hold the teleop key down, or publish with `--rate 10`. |
| The robot hums but does not move at low speed | Small motors need a minimum power to start turning. Increase the speed with `q` in the teleop. |
| One wheel turns the wrong way | Swap that motor's two power wires (M+ and M-) at the L298N. |
| A wheel's `position` in `/joint_states` goes down when the wheel rolls forward | Swap that encoder's two signal wires (C1 and C2). |
| The robot does not drive straight | Small differences between the two motors are normal in open-loop control. Switching on the PID controller helps. See [exercise 8](learn.md#exercise-8-tune-the-wheel-speed-controller-real-robot). |
| The ESP32 restarts when the motors start | The batteries are low, or the buck converter is not set to 5 V. Measure it with a multimeter. |
| `[IMU] MPU6050 init FAILED` on the serial monitor | Check the four IMU wires in the [Wiring Guide](wiring.md#step-5-imu-wiring-mpu6050). The robot still drives without the IMU, but `/imu` is not published. |

## RViz

| Problem | What to do |
|---------|------------|
| The robot model is white, or parts are missing, with a `No transform` error | The wheel angles are not arriving. Check that `/joint_states` is being published: `ros2 topic hz /joint_states`. |
| `Fixed Frame [odom] does not exist` | The `odometry_node` is not running, or it has not received any `/joint_states` yet. |
| The model does not move when the robot drives | Check `ros2 topic echo /odom --once`. If nothing arrives, `/joint_states` is missing. |
| `stream error` warnings every two seconds | These come from the WiFi camera bridge when it cannot reach a camera. Launch with `camera:=false`, or see [Camera](camera.md). |

## Simulation

See [Simulation: If something goes wrong](simulation.md#if-something-goes-wrong).

## Camera

See [Camera: If something goes wrong](camera.md#if-something-goes-wrong).
