# How MARPY Works

This page explains the ideas behind MARPY in plain language. You do not need to memorize it. Read it once before you start, then come back when a guide uses a word you do not know. There is a [glossary](#glossary) at the end.

## The big picture

A robot does three things over and over: it **senses** the world, it **decides** what to do, and it **acts**. MARPY splits that work between two computers.

- The **ESP32** is a small, cheap microcontroller that sits on the robot. It does the fast, simple jobs: reading the sensors and switching the motors.
- **Your PC** does the thinking. It runs ROS 2, shows you what the robot is doing, and sends it commands.

The two talk to each other by radio, either through a small [USB dongle](dongle.md) on the PC or over your WiFi network. [Choose Your Connection](connect.md) compares the two.

```mermaid
flowchart LR
    subgraph PC["Your PC"]
        teleop["Keyboard teleop"]
        agent["Link to the robot<br/>(dongle node or<br/>micro-ROS agent)"]
        odom["Odometry node"]
        rsp["Robot state publisher"]
        rviz["RViz"]
    end
    subgraph Robot["MARPY"]
        esp["ESP32"]
        driver["Motor driver"]
        motors["Motors and encoders"]
        imu["IMU"]
    end
    teleop -- "/cmd_vel" --> agent
    agent <-->|"radio"| esp
    esp --> driver --> motors
    motors -- "encoder pulses" --> esp
    imu --> esp
    agent -- "/joint_states" --> odom
    agent -- "/joint_states" --> rsp
    odom -- "/odom, TF" --> rviz
    rsp -- "TF" --> rviz
```

The rest of this page walks through that picture, first the hardware and then the software.

## The hardware

### Differential drive: steering with two wheels

MARPY has two powered wheels side by side and one free-rolling caster wheel for balance. This layout is called a **differential drive**, and it is the most common design for small robots because it needs no steering mechanism.

The robot steers by turning its two wheels at different speeds:

<img src="images/fig_diff_drive.svg" width="780" alt="Three top views of the robot: same wheel speeds drive straight, a faster right wheel curves left, opposite wheel directions spin in place"/>

Every motion of the robot can be described with just two numbers:

- **Linear velocity** `v`: how fast it moves forward, in meters per second
- **Angular velocity** `ω` (omega): how fast it turns, in radians per second. A positive value means turning left (counter-clockwise seen from above).

If the wheels are a distance `L` apart, the two wheel speeds and the two body speeds are related like this:

```
v = (v_right + v_left) / 2
ω = (v_right - v_left) / L
```

On MARPY the wheel radius is 33 mm and the wheels are 116 mm apart.

### Motors, the motor driver and PWM

The wheels are turned by two small DC gear motors. An ESP32 pin can only supply a tiny current, far too little for a motor, so a **motor driver** board (the L298N) sits in between. The ESP32 tells the driver what to do, and the driver switches the battery power to the motors.

The driver takes two kinds of signal per motor:

- Two **direction** pins choose forward or backward.
- One **PWM** pin sets the speed. PWM (pulse-width modulation) means switching the power on and off thousands of times per second. The larger the share of time it is on, the faster the motor turns.

### Encoders: measuring how far each wheel turned

Each motor has an **encoder** on its shaft. It sends a pulse to the ESP32 every time the motor turns a little. By counting pulses, the ESP32 knows how far each wheel has rotated, and from how fast the pulses arrive it knows the wheel speed.

MARPY's firmware counts 528 pulses for one full turn of a wheel (11 pulses per motor turn, times the 48:1 gearbox). One pulse therefore means the wheel rolled about 0.4 mm.

An encoder has two output channels, A and B, slightly offset from each other. Which one changes first tells the ESP32 whether the wheel is turning forward or backward.

### The IMU

The **IMU** (inertial measurement unit) is an MPU6050 chip. It measures acceleration along three axes and rotation speed around three axes. When the robot stands still on a table, the accelerometer reads about 9.8 m/s² upward, which is gravity. MARPY publishes the raw IMU readings so you can experiment with them. The current software does not use them for navigation.

### Power

Two 18650 lithium cells in series give about 7.4 V. That goes straight to the motor driver for the motors. A **buck converter** lowers it to 5 V for the ESP32 and the encoders.

## The software

### The firmware

The program that runs on the ESP32 is called the **firmware**. It lives in the [marpy_firmware](https://github.com/LevinTamir/marpy_firmware) repository. Many times per second it:

1. Receives the latest speed command from the PC
2. Works out how fast each wheel should turn, using the differential-drive formulas above
3. Sets the motor PWM to match
4. Sends the wheel positions (20 times per second) and the IMU readings (50 times per second) back to the PC

Inside the firmware, a speed command goes through these stages:

```mermaid
flowchart LR
    cmd(["/cmd_vel<br/>forward and turn speed"]) --> scale["Scale to suit<br/>the motors"]
    scale --> split["Split into<br/>left and right<br/>wheel speeds"]
    split --> smooth["Smooth<br/>sudden changes"]
    smooth --> pwm["Convert to<br/>PWM power"]
    pid["PID correction<br/>(off by default)"] -.-> pwm
    enc(["Encoder<br/>speed"]) -.-> pid
    pwm --> motor(["Motor driver"])
```

It also has a safety rule: if no command arrives for half a second, it stops the motors. A robot that loses its radio connection should not keep driving.

> [!NOTE]
> With the default settings the firmware does not use the encoders to correct the wheel speed. It simply maps the requested speed to a motor power, which is called **open-loop** control. The real speed will be close to what you asked for, but not exact, and it drops as the batteries drain. [Learn ROS 2 with MARPY](learn.md#exercise-8-tune-the-wheel-speed-controller-real-robot) shows how to switch on **closed-loop** (PID) control and tune it.

### ROS 2 in five minutes

**ROS 2** (Robot Operating System 2) is not an operating system. It is a set of tools and libraries that let many small programs work together as one robot. These are the words you will meet in every guide:

| Word | Meaning | Example in MARPY |
|------|---------|------------------|
| **Node** | One running program that does one job | `odometry_node` works out the robot's position |
| **Topic** | A named channel that nodes use to share data. Any node can **publish** to it, and any node can **subscribe** to it. | `/cmd_vel` carries speed commands |
| **Message** | One piece of data sent on a topic. Each topic has a fixed message type. | A `Twist` message holds a linear and an angular velocity |
| **Package** | A folder containing related nodes and files | `marpy_localization` |
| **Workspace** | A folder containing the packages you build yourself | `~/marpy_ws` |
| **Launch file** | A script that starts several nodes with one command | `sim.launch.py` |

The important idea is that nodes do not know about each other. The keyboard teleop node publishes speed commands to `/cmd_vel` and does not care who listens. That is why you can swap the real robot for a simulated one, or the keyboard for your own program, without changing anything else.

### Two ways to reach the robot

The ESP32 has to exchange messages with ROS 2 on your PC. MARPY can do that in two ways.

**With the USB dongle**, the ESP32 sends small radio packets straight to a second ESP32 plugged into your PC. A node on the PC, `marpy_dongle`, turns those packets into ROS 2 messages and back. The [USB Dongle guide](dongle.md#how-it-works) describes the protocol.

**Over WiFi**, the ESP32 runs micro-ROS, which the next section explains.

Either way, the rest of the system sees the same topics.

### micro-ROS and the agent

A full ROS 2 installation is far too large for an ESP32. **micro-ROS** is a small version of ROS 2 made for microcontrollers. It lets the ESP32 publish and subscribe to topics, with one catch: it cannot talk to other ROS 2 nodes directly. It needs a helper program on the PC called the **micro-ROS agent**.

The agent is a translator. The ESP32 talks to the agent over WiFi, and the agent repeats everything to the rest of ROS 2 and back. To every other node, the ESP32 simply looks like a normal node called `marpy`.

This is why, on the WiFi path, the ESP32 must know your PC's IP address, and why the agent must be running before the robot will respond.

### MARPY's topics

| Topic | Message type | Published by | What it carries |
|-------|--------------|--------------|-----------------|
| `/cmd_vel` | `geometry_msgs/Twist` | You (teleop or your own node) | The speed you want: `linear.x` in m/s and `angular.z` in rad/s |
| `/joint_states` | `sensor_msgs/JointState` | The robot, 20 times per second | How far each wheel has turned, in radians, and how fast |
| `/imu` | `sensor_msgs/Imu` | The robot, 50 times per second | Raw acceleration and rotation speed |
| `/odom` | `nav_msgs/Odometry` | `odometry_node` | The estimated position and speed of the robot |
| `/odom_path` | `nav_msgs/Path` | `odometry_node` | The route the robot has driven so far |
| `/pid_gains` | `std_msgs/Float32MultiArray` | You, when tuning | New settings for the wheel speed controller: `[Kp, Ki, Kd]` |
| `/camera/image_raw` | `sensor_msgs/Image` | `marpy_cam_bridge` or `marpy_dongle` (optional camera) | Camera pictures |

In simulation, Gazebo publishes `/joint_states` and `/imu` and listens to `/cmd_vel` in place of the ESP32.

### Odometry: where am I?

MARPY has no GPS. It estimates its position by **odometry**: starting from a known point and adding up every small movement of the wheels. Sailors call the same idea dead reckoning.

<img src="images/fig_odometry.svg" width="780" alt="The robot before and after a small step along a curve, with the distance rolled by each wheel and the four steps of the calculation"/>

Each time a `/joint_states` message arrives, `odometry_node` does this:

1. Works out how far each wheel rolled since the last message (change in angle times wheel radius)
2. Averages the two distances to get how far the robot moved forward
3. Divides their difference by the wheel separation to get how much the robot turned
4. Adds that small step to its running estimate of position `x`, `y` and heading

The calculation is short and worth reading. It is in the [marpy_localization](../src/marpy_localization/marpy_localization/) package.

Odometry drifts. Wheels slip, the floor is uneven, and the wheel measurements are never perfect, so small errors add up the longer the robot drives. This is normal, and fixing it with other sensors is a large part of what robotics is about.

### TF: keeping track of frames

A robot is full of **coordinate frames**: one for the body, one for each wheel, one for each sensor. ROS 2 keeps track of how they relate to each other with a system called **TF** (transform). MARPY's frames form this tree:

```mermaid
flowchart TD
    odom["<b>odom</b><br/>where the robot started"] -- "published by odometry_node<br/>(moves as the robot drives)" --> bf["<b>base_footprint</b><br/>the floor under the robot"]
    bf --> bl["<b>base_link</b><br/>the robot's body"]
    bl -- "turns with the wheel" --> lw["left_wheel"]
    bl -- "turns with the wheel" --> rw["right_wheel"]
    bl --> cw["caster_wheel"]
    bl --> imu["imu_link"]
```

`odometry_node` publishes the link from `odom` to `base_footprint`, which is the robot's estimated position. A standard node called `robot_state_publisher` publishes all the others using the robot model and the wheel angles.

### URDF: the robot model

The **URDF** is a file that describes the robot's shape: its parts (**links**), how they connect (**joints**), and what they look like. RViz uses it to draw the robot, and Gazebo uses it to simulate it. MARPY's model is in [marpy.xacro](../src/marpy_description/urdf/marpy.xacro). Xacro is a small macro language that makes URDF files shorter to write.

### RViz and Gazebo

These two tools are easy to confuse.

- **RViz** is a viewer. It shows what the robot believes: its model, its estimated position, its sensor data. It works the same with the real robot and with the simulation.
- **Gazebo** is a simulator. It pretends to be the real world: it has physics, and it moves a virtual robot when it receives motor commands.

### Simulation and reality use the same software

In simulation, Gazebo replaces the ESP32 and the physical robot. It subscribes to `/cmd_vel` and publishes `/joint_states` and `/imu`, exactly like the firmware does. Everything else (odometry, TF, RViz, teleop, your own nodes) runs unchanged. You can write and test code in simulation, then run the same code on the real robot.

## Glossary

| Term | Meaning |
|------|---------|
| **Agent** | Short for micro-ROS agent. The program on the PC that connects the ESP32 to ROS 2 on the WiFi path. |
| **Closed-loop control** | Control that measures the result and corrects itself. See PID. |
| **colcon** | The tool that builds a ROS 2 workspace. |
| **Differential drive** | A robot that steers by turning two side-by-side wheels at different speeds. |
| **Dongle** | A small ESP32 board that plugs into the PC and talks to the robot by radio. |
| **Encoder** | A sensor that measures how far a motor shaft has turned. |
| **ESP32** | The microcontroller on the robot. |
| **ESP-NOW** | A way for two ESP32 boards to exchange small radio packets without a network. The dongle uses it. |
| **Firmware** | The program that runs on a microcontroller. |
| **Flashing** | Copying firmware onto a microcontroller. |
| **Frame** | A coordinate system attached to something, such as the robot's body. |
| **Gazebo** | The physics simulator. |
| **GPIO** | General-purpose input/output. A pin on the ESP32 that a program can read or switch. |
| **H-bridge** | The circuit inside a motor driver that can run a motor in either direction. |
| **I2C** | A two-wire connection for talking to chips such as the IMU. |
| **IMU** | Inertial measurement unit. A sensor for acceleration and rotation speed. |
| **Launch file** | A script that starts several ROS 2 nodes at once. |
| **micro-ROS** | A small version of ROS 2 for microcontrollers. |
| **Node** | One running ROS 2 program. |
| **Odometry** | Estimating position by adding up wheel movement. |
| **Open-loop control** | Control that sends a command without checking the result. |
| **Pairing** | Introducing a robot and a dongle to each other, once, so they connect by themselves afterwards. |
| **PID** | A common closed-loop controller. It compares the measured speed with the wanted speed and adjusts the motor power to close the gap. |
| **PlatformIO** | The tool used to build and flash the firmware. |
| **PWM** | Pulse-width modulation. Controlling power by switching it on and off very quickly. |
| **Radian** | A unit of angle. A full turn is 2π radians, about 6.28. |
| **ROS 2** | A set of tools and libraries for building robot software from small programs. |
| **RViz** | The 3D viewer for ROS 2 data. |
| **Sourcing** | Running `source some/setup.bash` so a terminal knows where ROS 2 and your workspace are. |
| **Teleop** | Short for teleoperation. Driving the robot by hand, for example from the keyboard. |
| **TF** | The ROS 2 system that tracks how coordinate frames relate to each other. |
| **Topic** | A named channel that nodes use to exchange messages. |
| **Twist** | The message type for a velocity command. |
| **URDF** | The file format that describes a robot's shape and joints. |
| **Workspace** | The folder where you build your own ROS 2 packages. |

## Next step

- No hardware yet: go to [PC Setup](ros2-setup.md), then [Simulation](simulation.md).
- Building the robot: go to the [Bill of Materials](bom.md).
