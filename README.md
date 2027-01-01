<p align="center">
  <img src="docs/images/marpy_banner.jpeg" width="100%" alt="MARPY - Most Affordable ROS2 Platform Yet"/>
</p>

<div align="center">

[![Ubuntu 24.04](https://img.shields.io/badge/Ubuntu-24.04-E95420?logo=ubuntu&logoColor=white)](https://ubuntu.com/) [![ROS2 Jazzy](https://img.shields.io/badge/ROS2-Jazzy-22314E?logo=ros&logoColor=white)](https://docs.ros.org/en/jazzy/) [![micro-ROS](https://img.shields.io/badge/micro--ROS-ESP32-orange)](https://micro.ros.org/) [![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

</div>

MARPY (**M**ost **A**ffordable **R**OS2 **P**latform **Y**et) is a cheap, open-source, 3D-printed two-wheeled robot for people who want to learn robotics and ROS 2 on real hardware. The parts cost about $50, and you can try everything in simulation before you buy anything.

You do not need any robotics or ROS experience. You need to be comfortable typing commands into a Linux terminal, and the guides explain the rest as you go.

## What you will learn

- How a **differential-drive** robot moves and steers with two wheels
- How motors, encoders and an IMU are wired to a microcontroller (an ESP32)
- The core ideas of **ROS 2**: nodes, topics, messages, launch files, TF and RViz
- How a tiny microcontroller joins a ROS 2 system using **micro-ROS**
- How a robot estimates its own position from wheel rotation (**odometry**)
- How to test the same software in a **Gazebo** simulation and on the real robot

## Pick your path

You can follow either path on its own. Many people start with the simulation while they wait for parts to arrive.

### Path A: Try it in simulation (no hardware)

| Step | Guide | What you do |
|------|-------|-------------|
| 1 | [How MARPY Works](docs/concepts.md) | Read a short introduction to the robot and to ROS 2 |
| 2 | [PC Setup](docs/ros2-setup.md) | Install ROS 2 and build this workspace |
| 3 | [Simulation](docs/simulation.md) | Drive a virtual MARPY in Gazebo |
| 4 | [Learn ROS 2 with MARPY](docs/learn.md) | Hands-on exercises that work in simulation and on the real robot |

### Path B: Build the real robot

| Step | Guide | What you do |
|------|-------|-------------|
| 1 | [How MARPY Works](docs/concepts.md) | Read a short introduction to the robot and to ROS 2 |
| 2 | [Bill of Materials](docs/bom.md) | Buy the parts and print the chassis |
| 3 | [Assembly](docs/assembly.md) | Build the robot |
| 4 | [Wiring](docs/wiring.md) | Connect the electronics |
| 5 | [Firmware Setup](docs/firmware-setup.md) | Put the MARPY program on the ESP32 |
| 6 | [PC Setup](docs/ros2-setup.md) | Install ROS 2 and build this workspace |
| 7 | [First Drive](docs/first-drive.md) | Connect to the robot and drive it from your keyboard |
| 8 | [Learn ROS 2 with MARPY](docs/learn.md) | Hands-on exercises |
| Optional | [Camera](docs/camera.md) | Add an ESP32-CAM and see video in RViz |
| Optional | [USB Dongle](docs/dongle.md) | Drive the robot through a USB dongle, with no Wi-Fi setup (new, not yet tried on hardware) |

Stuck on a step? See [Troubleshooting](docs/troubleshooting.md).

## Demos

**Real robot:**

[![MARPY real robot demo](docs/images/demo_real_thumb.jpg)](https://youtu.be/ZrNPOut3CuA)

**Simulation:**

[![MARPY simulation demo](docs/images/demo_sim_thumb.jpg)](https://youtu.be/tEwZcNDOt3I)

## What you need

**For the simulation**

- A PC running Ubuntu 24.04
- ROS 2 Jazzy (the [PC Setup](docs/ros2-setup.md) guide covers installing it)

**For the real robot, also**

- The parts in the [Bill of Materials](docs/bom.md) and access to a 3D printer
- [PlatformIO](https://platformio.org/), the tool that puts the firmware on the ESP32 (covered in [Firmware Setup](docs/firmware-setup.md))
- A 2.4 GHz WiFi network that both the PC and the robot can join. A phone hotspot works well (verified on iOS). The ESP32 cannot use 5 GHz networks, so make sure the hotspot is set to 2.4 GHz.

## How it fits together

```mermaid
flowchart LR
    subgraph PC["Your PC (Ubuntu 24.04, ROS 2 Jazzy)"]
        teleop["Keyboard teleop"]
        agent["micro-ROS agent"]
        odom["Odometry node"]
        rviz["RViz"]
    end
    subgraph Robot["MARPY"]
        esp["ESP32"]
        motors["Motors and encoders"]
        imu["IMU"]
    end
    teleop -- "/cmd_vel" --> agent
    agent <-->|"WiFi"| esp
    esp --> motors
    imu --> esp
    agent -- "/joint_states, /imu" --> odom
    odom -- "/odom" --> rviz
```

Your keyboard produces speed commands on a ROS 2 topic called `/cmd_vel`. The micro-ROS agent passes them over WiFi to the ESP32, which drives the motors. The ESP32 sends wheel positions and IMU readings back, and a node on the PC turns the wheel positions into an estimate of where the robot is. In simulation, Gazebo takes the place of the robot and everything on the PC side stays the same.

[How MARPY Works](docs/concepts.md) explains each piece in plain language.

## Repository structure

```
marpy_ws/
├── README.md                ← You are here
├── docs/
│   ├── concepts.md          ← How MARPY works, robotics and ROS 2 basics
│   ├── bom.md               ← Bill of materials and purchase links
│   ├── assembly.md          ← Step-by-step build guide
│   ├── wiring.md            ← Wiring diagram and pin tables
│   ├── firmware-setup.md    ← Flash the ESP32
│   ├── ros2-setup.md        ← Install ROS 2 and build the workspace
│   ├── first-drive.md       ← Connect to the real robot and drive it
│   ├── simulation.md        ← Run MARPY in Gazebo
│   ├── learn.md             ← Hands-on ROS 2 exercises
│   ├── camera.md            ← Optional ESP32-CAM
│   ├── troubleshooting.md   ← Fixes for common problems
│   └── images/              ← Photos and diagrams
├── src/
│   ├── marpy_description/   ← Robot model (URDF), meshes, Gazebo world, RViz config
│   ├── marpy_localization/  ← Wheel odometry node
│   ├── marpy_cam_bridge/    ← Turns the camera's video stream into a ROS 2 image topic
│   └── marpy_bringup/       ← Launch files for the simulation and the real robot
└── docker/
    ├── docker-compose.yml   ← micro-ROS agent and a ROS 2 development container
    ├── Dockerfile           ← ROS 2 Jazzy development environment
    └── entrypoint.sh
```

## Firmware repositories

The programs that run on the robot's microcontrollers live in two separate repositories:

- **[marpy_firmware](https://github.com/LevinTamir/marpy_firmware)**: the ESP32 drive controller. It runs micro-ROS, controls the motors, and reads the encoders and the IMU.
- **[marpy_cam_firmware](https://github.com/LevinTamir/marpy_cam_firmware)** *(optional)*: the ESP32-CAM. It serves a video stream over HTTP, which the `marpy_cam_bridge` node republishes as a ROS 2 image topic.

## Contributing

Contributions are welcome. If something in these guides confused you, that is a bug in the documentation, so please open an issue and say where you got stuck. If you build a MARPY, open an issue with photos so everyone can see it.

## License

MIT. See [LICENSE](LICENSE).
