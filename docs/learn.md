# Learn ROS 2 with MARPY

Driving the robot with the keyboard is the start. These exercises show you what is going on underneath, using the standard ROS 2 tools that work on any robot.

Every exercise works in the [simulation](simulation.md) and on the real robot, unless its title says otherwise. If a word is new, look it up in [How MARPY Works](concepts.md).

## Before each session

Start MARPY, either simulated or real, and leave it running.

**Simulation:**

```bash
ros2 launch marpy_bringup sim.launch.py
```

**Real robot with the USB dongle:** plug in the dongle, switch on the robot, then:

```bash
ros2 launch marpy_bringup marpy.launch.py
```

**Real robot over WiFi:**

```bash
# Terminal 1
docker run -it --rm --net=host microros/micro-ros-agent:jazzy udp4 --port 8888 -v6

# Terminal 2, after switching on the robot
ros2 launch marpy_bringup real.launch.py camera:=false
```

Type the commands for the exercises in a new terminal.

## Exercise 1: See which programs are running

A ROS 2 system is made of **nodes** that exchange data on **topics**. List the nodes:

```bash
ros2 node list
```

Then list the topics:

```bash
ros2 topic list
```

Ask for details about one topic:

```bash
ros2 topic info /cmd_vel
```

The answer tells you the message type and how many nodes publish and subscribe to the topic.

Now draw the whole system as a picture:

```bash
rqt_graph
```

In the window, set the drop-down at the top left to **Nodes/Topics (all)** and click the refresh button. Ovals are nodes, and boxes are topics.

**Try it:** Start the keyboard teleop in another terminal and refresh the graph. What changed? Which node is `/cmd_vel` connected to now?

## Exercise 2: Read the data on a topic

Every topic carries one type of message. See what a velocity command looks like:

```bash
ros2 interface show geometry_msgs/msg/Twist
```

A `Twist` has a `linear` part and an `angular` part, each with `x`, `y` and `z`. A robot on wheels can only drive forward and turn, so MARPY uses just two of the six numbers: `linear.x` and `angular.z`.

Now watch the wheel data arrive:

```bash
ros2 topic echo /joint_states
```

Each message lists two joints, `left_wheel_joint` and `right_wheel_joint`, with a `position` (angle in radians) and a `velocity` (radians per second). Press `Ctrl+C` to stop.

Measure how often the messages arrive:

```bash
ros2 topic hz /joint_states
```

It should report about 20 messages per second.

**Try it:** Drive forward and watch `position`. One full turn of a wheel adds 2π, about 6.28, to its position. The wheel's radius is 33 mm. How far does the robot move when the position grows by 6.28? (Answer: one wheel circumference, 2π × 33 mm, about 207 mm.)

## Exercise 3: Drive without the keyboard tool

The teleop program is nothing special. It publishes `Twist` messages on `/cmd_vel`, and you can do the same by hand. Stop the teleop first, then run:

```bash
ros2 topic pub --rate 10 /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.5}, angular: {z: 0.0}}"
```

The robot drives forward until you press `Ctrl+C`.

The `--rate 10` option repeats the message 10 times per second. The real robot needs that, because its firmware stops the motors when no command arrives for half a second.

In simulation the robot can keep moving after `Ctrl+C`. Stop it with one more message:

```bash
ros2 topic pub --once /cmd_vel geometry_msgs/msg/Twist "{}"
```

An empty `{}` means all values are zero.

**Try it:** Make the robot drive in a circle by setting both `linear.x` and `angular.z`. What happens to the size of the circle when you double `angular.z`?

## Exercise 4: Watch the robot estimate its position

The `odometry_node` adds up the wheel movement to estimate where the robot is. [How MARPY Works](concepts.md#odometry-where-am-i) explains the method. Watch its estimate:

```bash
ros2 topic echo /odom --field pose.pose.position
```

`x` is how far the robot has moved forward from its starting point, in meters, and `y` is how far it has moved to the left.

**Try it:**

1. Restart MARPY so the position starts at zero. On the real robot, mark its starting place on the floor with tape.
2. Drive straight forward for a while and stop.
3. Read `x`. On the real robot, measure the true distance with a ruler. How close is the estimate?
4. Now drive a long loop with many turns and come back to the starting place. How far from zero is the estimate?

The error after the loop is called **drift**. Turns cause more of it than straight lines, because a small error in the heading moves every later position estimate.

## Exercise 5: Look at the coordinate frames

ROS 2 tracks the position of every part of the robot with [TF](concepts.md#tf-keeping-track-of-frames). Draw the tree of frames:

```bash
cd ~
ros2 run tf2_tools view_frames
```

After five seconds it saves a PDF file named `frames_` plus the date in the current folder. Open it to see how the frames connect, from `odom` down to the wheels.

Ask for the position of one frame relative to another:

```bash
ros2 run tf2_ros tf2_echo odom base_footprint
```

This prints where the robot is (`base_footprint`) relative to where it started (`odom`). It is the same information as `/odom`, delivered through TF.

**Try it:** In RViz, expand the **TF** display and tick **Show Names**. Drive around and watch which frames move relative to `odom`. Change **Fixed Frame** under Global Options from `odom` to `base_link`. Why does the robot now stand still while the path moves?

## Exercise 6: Read the IMU

```bash
ros2 topic echo /imu --field linear_acceleration
```

With the robot standing still and level, `z` is close to 9.8. That is gravity, in m/s².

Now watch the rotation speed while you spin the robot in place with the teleop:

```bash
ros2 topic echo /imu --field angular_velocity
```

You can also draw a live plot:

```bash
ros2 run rqt_plot rqt_plot /imu/angular_velocity/z
```

**Try it (real robot):** Pick the robot up and tilt it forward. Gravity moves from `z` into `x`. Could you compute the tilt angle from those two numbers?

## Exercise 7: Write your first node

Time to write a program that drives the robot. The example [drive_square.py](examples/drive_square.py) is a complete ROS 2 node in about 50 lines. It publishes to `/cmd_vel` to drive forward, turn, and repeat four times.

Run it:

```bash
cd ~/marpy_ws/docs/examples
python3 drive_square.py
```

Watch the path in RViz. It is probably not a clean square, because the script only knows how long to turn, not how far the robot has turned. The turn time that gives a 90 degree corner is different in simulation and on the real robot, and on the real robot it changes with the floor and the battery charge.

**Try it:**

1. Open the file and read it. Find the line that creates the publisher and the function that sends the commands.
2. Change `TURN_SECONDS` until the corners are close to 90 degrees.
3. Run it several times. Does the robot end in the same place each time?

What you just saw is the weakness of **open-loop** control: sending commands without checking the result.

**Challenge:** Make the script subscribe to `/odom`, and turn until the measured heading has changed by 90 degrees, however long that takes. That is **closed-loop** control. The official [publisher and subscriber tutorial](https://docs.ros.org/en/jazzy/Tutorials/Beginner-Client-Libraries/Writing-A-Simple-Py-Publisher-And-Subscriber.html) shows how to write a subscriber.

## Exercise 8: Tune the wheel speed controller (real robot)

By default the firmware converts the requested wheel speed directly into motor power. Nothing checks whether the wheel really reaches that speed. The firmware also contains a **PID controller** for each wheel, which compares the speed measured by the encoder with the requested speed and adjusts the motor power to close the gap. It is switched off until you give it gains.

The three gains are:

| Gain | What it reacts to |
|------|-------------------|
| `Kp` | The error right now |
| `Ki` | The error added up over time. It removes a steady error that `Kp` leaves behind. |
| `Kd` | How fast the error is changing. Usually left at 0 on MARPY, because the speed measurement is too noisy. |

1. Put the robot on a box so that its wheels are off the ground.
2. Plot the measured wheel speeds:

   ```bash
   ros2 run rqt_plot rqt_plot "/joint_states/velocity[0]" "/joint_states/velocity[1]"
   ```

3. In another terminal, drive forward at a steady speed, as in exercise 3.
4. In a third terminal, switch on the controller with the suggested starting gains:

   ```bash
   ros2 topic pub --once /pid_gains std_msgs/msg/Float32MultiArray "{data: [200.0, 100.0, 0.0]}"
   ```

5. Watch the plot. Slow a wheel with your finger. With the controller on, the firmware pushes harder to keep the speed.

**Try it:** Change one gain at a time and send the message again. What happens when `Kp` is much too high? What happens with `Ki` at zero?

The gains are forgotten when the ESP32 restarts. To switch the controller off again, send `[0.0, 0.0, 0.0]`. To keep a set of gains, write them into `include/motor_config.h` in the firmware and flash it again.

## Exercise 9: Read the code

The MARPY code is small on purpose. Now that you know what each part does, read how it does it.

| File | What to look for |
|------|------------------|
| [diff_drive.py](../src/marpy_localization/marpy_localization/diff_drive.py) | The differential-drive calculation, in the `update` function |
| [odometry_node.py](../src/marpy_localization/marpy_localization/odometry_node.py) | How a node subscribes to `/joint_states` and publishes `/odom` and TF |
| [real.launch.py](../src/marpy_bringup/launch/real.launch.py) | How one file starts four nodes |
| [sim.launch.py](../src/marpy_bringup/launch/sim.launch.py) | What is different in simulation, and what is the same |
| [marpy.xacro](../src/marpy_description/urdf/marpy.xacro) | How links and joints describe the robot |
| [marpy_gazebo.xacro](../src/marpy_description/urdf/marpy_gazebo.xacro) | The simulator plugins that stand in for the motors and the IMU |
| [motors.cpp](https://github.com/LevinTamir/marpy_firmware/blob/main/src/motors.cpp) in the firmware | How a `/cmd_vel` message becomes two motor signals |
| [microros.cpp](https://github.com/LevinTamir/marpy_firmware/blob/main/src/microros.cpp) in the firmware | How a microcontroller publishes and subscribes to topics |

## Ideas for your own projects

- Stop the robot automatically after it has driven one meter, using `/odom`.
- Draw a shape of your choice and compare the planned path with `/odom_path`.
- Estimate the heading from the IMU's `angular_velocity.z` and compare it with the heading from the wheels.
- Add obstacles to the simulation with [your own world](simulation.md#use-your-own-world).

## Where to learn more

- [ROS 2 Jazzy tutorials](https://docs.ros.org/en/jazzy/Tutorials.html), the official step-by-step course
- [ROS 2 concepts](https://docs.ros.org/en/jazzy/Concepts.html), for deeper explanations of nodes, topics and TF
- [micro-ROS](https://micro.ros.org/), for ROS 2 on microcontrollers
- [Gazebo documentation](https://gazebosim.org/docs), for building simulated worlds
