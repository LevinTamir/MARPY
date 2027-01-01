# Simulation

Drive MARPY in the Gazebo simulator, with no hardware at all. The simulated robot uses the same topics as the real one, so everything you learn here carries over. See [How MARPY Works](concepts.md#simulation-and-reality-use-the-same-software) for why.

## Before you start

Complete the [PC Setup](ros2-setup.md). Its `rosdep` step installs Gazebo and the other packages the simulation needs.

If you skipped `rosdep`, you can install the packages by hand:

```bash
sudo apt update
sudo apt install -y \
  ros-jazzy-ros-gz-sim \
  ros-jazzy-ros-gz-bridge \
  ros-jazzy-robot-state-publisher \
  ros-jazzy-xacro \
  ros-jazzy-rviz2 \
  ros-jazzy-teleop-twist-keyboard
```

## 1. Start the simulation (terminal 1)

```bash
ros2 launch marpy_bringup sim.launch.py
```

> [!TIP]
> `ros2 launch marpy_bringup marpy.launch.py` starts the same simulation whenever no [USB dongle](dongle.md) is plugged in. With a dongle plugged in, it drives the real robot instead.

Two windows open:

- **Gazebo** shows the simulated world, with MARPY standing on an empty floor. This plays the part of the real robot.
- **RViz** shows what the robot's software believes: the robot model, its coordinate frames, and the path it has driven.

Behind the windows, the launch file also starts the `odometry_node`, which estimates the robot's position from the wheel rotation. It is the same node the real robot uses.

The windows can take up to a minute to appear the first time.

## 2. Drive (terminal 2)

Open a second terminal (`Ctrl+Alt+T`) and run:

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

You should see:

- The robot moving in Gazebo
- The robot model moving the same way in RViz
- A line in RViz that traces the path the robot has driven

> [!NOTE]
> The simulated robot can keep moving after you release a key. Press `k` to stop it. The real robot stops by itself half a second after the last command.

## 3. Shut down

Press `Ctrl+C` in both terminals.

## What next?

Work through [Learn ROS 2 with MARPY](learn.md). The exercises show you what is happening behind the two windows.

## Extras

### Show the path in RViz

If the path line is missing in RViz:

1. Click **Add** in the Displays panel.
2. Choose the **By topic** tab, then `/odom_path`, then **Path**.
3. Click **OK**.

### Use your own world

The world files are in `src/marpy_description/worlds/`, in SDF format. To use your own:

1. Save it in that folder, for example as `my_world.sdf`.
2. Build the workspace again, so the new file is installed:

   ```bash
   cd ~/marpy_ws
   colcon build --symlink-install
   ```

3. Start the simulation with the file name, without `.sdf`:

   ```bash
   ros2 launch marpy_bringup sim.launch.py world_name:=my_world
   ```

### Look at the robot model only

To open RViz with the robot model and no simulator:

```bash
ros2 launch marpy_description display.launch.py
```

A small window with two sliders opens next to RViz. Nothing is measuring the wheel angles here, so the sliders stand in for the wheel encoders: move them and watch the wheels turn.

## If something goes wrong

**Gazebo does not start or hangs.** Old processes from an earlier run are probably still alive. Stop them, then start again:

```bash
pkill -9 -f "gz sim|rviz2|robot_state_publisher|parameter_bridge"
```

**The robot does not move.**

- Make sure the teleop terminal is selected when you press keys.
- Check that the simulation is running: `ros2 topic list` should include `/cmd_vel`.

**There is no path in RViz.**

- Check that the odometry node is running: `ros2 node list` should include `/odometry_node`.
- Check that it is publishing: `ros2 topic echo /odom_path --once`.

More fixes are in [Troubleshooting](troubleshooting.md).
