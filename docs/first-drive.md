# First Drive (WiFi)

In this guide you connect your PC to the real robot over WiFi and drive it from the keyboard.

If you use the USB dongle, its own guide covers the first drive: see [USB Dongle](dongle.md).

```mermaid
flowchart LR
    a["1. Start the<br/>micro-ROS agent"] --> b["2. Switch on<br/>the robot"]
    b --> c["3. Check the<br/>topics"]
    c --> d["4. Launch the<br/>MARPY software"]
    d --> e["5. Drive with<br/>the keyboard"]
```

## Before you start

- [ ] The robot is [assembled](assembly.md) and [wired](wiring.md)
- [ ] The ESP32 is [flashed](firmware-setup.md) with your WiFi details and your PC's IP address
- [ ] The [PC Setup](ros2-setup.md) is complete, including Docker
- [ ] Your PC is connected to the **same WiFi network** you entered in the firmware
- [ ] The USB cable is **unplugged** from the ESP32

> [!CAUTION]
> Never have the USB cable plugged in while the battery switch is on. See the warning in the [Wiring Guide](wiring.md).

For the first test, put the robot on a box or a roll of tape so that its **wheels are off the ground**. If something is wired backwards, it will not drive off the table.

You will use four terminals. Open each one with `Ctrl+Alt+T`.

## 1. Start the micro-ROS agent (terminal 1)

The [agent](concepts.md#micro-ros-and-the-agent) connects the ESP32 to ROS 2 on your PC.

```bash
docker run -it --rm --net=host microros/micro-ros-agent:jazzy udp4 --port 8888 -v6
```

You should see a line ending in `running...` and `port: 8888`. Leave this terminal open. The agent must keep running the whole time you use the robot.

## 2. Switch on the robot

Turn on the battery switch. The ESP32 takes a few seconds to join your WiFi and find the agent. When it does, many new lines scroll past in terminal 1, with words such as `create_client`, `create_topic` and `create_publisher`.

If nothing appears in terminal 1 after 30 seconds, see [Troubleshooting](troubleshooting.md#the-robot-does-not-connect-to-the-agent).

## 3. Check that the robot is talking (terminal 2)

```bash
ros2 topic list
```

The list should include these four topics, which come from the ESP32:

```
/cmd_vel
/imu
/joint_states
/pid_gains
```

Now look at the live wheel data:

```bash
ros2 topic echo /joint_states
```

Messages scroll past. Turn one wheel by hand and watch a number under `position` change. That number is the wheel's angle in radians, measured by the encoder. Press `Ctrl+C` to stop.

Send one speed command:

```bash
ros2 topic pub --once /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.5}}"
```

Both wheels should turn forward briefly and then stop. They stop by themselves because the firmware halts the motors when no new command arrives for half a second.

> [!TIP]
> If a wheel turns backward, or a `position` number goes down when the wheel rolls forward, see the tip in [Wiring, step 3](wiring.md#step-3-motor-wiring-l298n-to-motors).

## 4. Start the MARPY software (terminal 3)

```bash
ros2 launch marpy_bringup real.launch.py camera:=false
```

Leave out `camera:=false` if your robot has the optional [camera](camera.md).

This one command starts these programs:

| Program | What it does |
|---------|--------------|
| `robot_state_publisher` | Publishes the positions of the robot's parts from its model |
| `odometry_node` | Estimates where the robot is from the wheel rotation |
| `marpy_cam_bridge` | Receives video from the optional camera. Not started with `camera:=false`. |
| `rviz2` | Opens RViz, a 3D view of the robot |

The RViz window opens and shows the robot model.

## 5. Drive (terminal 4)

```bash
ros2 run teleop_twist_keyboard teleop_twist_keyboard
```

Keep this terminal selected, because it reads your key presses.

| Key | Action |
|-----|--------|
| `i` | Forward |
| `,` | Backward |
| `j` | Turn left |
| `l` | Turn right |
| `u` `o` `m` `.` | Drive in a curve |
| `k` | Stop |
| `q` / `z` | Increase / decrease all speeds by 10% |

**Hold a key down** to keep moving. The robot stops about half a second after you release it.

When the wheels turn the right way, put the robot on the floor and drive it around. In RViz the model moves, and a line shows the path it has driven.

The speeds are approximate. The firmware scales the commands down to suit the small motors, and the top speed is about 0.24 m/s. See [How MARPY Works](concepts.md#the-firmware).

## 6. Shut down

1. Press `Ctrl+C` in terminals 4, 3 and 1.
2. Turn off the robot's battery switch.

## Every time after this

```bash
# Terminal 1: micro-ROS agent
docker run -it --rm --net=host microros/micro-ros-agent:jazzy udp4 --port 8888 -v6

# Switch on the robot, then:

# Terminal 2: robot software and RViz
ros2 launch marpy_bringup real.launch.py camera:=false

# Terminal 3: keyboard driving
ros2 run teleop_twist_keyboard teleop_twist_keyboard
```

> [!IMPORTANT]
> If you restart the agent while the robot is on, press the **EN** button on the ESP32. The firmware only connects to the agent when it starts up.

If your PC gets a different IP address, for example on another WiFi network, you need to [flash the firmware again](firmware-setup.md#3-enter-your-wifi-details-and-your-pcs-ip-address) with the new address.

## Network settings

| Setting | Value |
|---------|-------|
| WiFi | 2.4 GHz. The PC and the ESP32 must be on the same network. |
| Agent port | 8888 (UDP) |
| ROS domain ID | 0 (the default) |
| Firewall | If you use `ufw`, allow the agent port: `sudo ufw allow 8888/udp` |

## Next step

- [Learn ROS 2 with MARPY](learn.md): exercises to explore what you just built
- [Camera](camera.md): add the optional camera
