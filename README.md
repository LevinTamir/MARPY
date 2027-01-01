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

```mermaid
flowchart TD
    start(["Start here"]) --> concepts["How MARPY Works"]
    concepts --> q{"Do you have<br/>the hardware?"}
    q -- "Not yet" --> pc1["PC Setup"]
    pc1 --> sim["Simulation"]
    sim --> learn["Learn ROS 2 with MARPY"]
    q -- "Yes, or ordering it" --> bom["Bill of Materials"]
    bom --> asm["Assembly"]
    asm --> wire["Wiring"]
    wire --> pc2["PC Setup"]
    pc2 --> conn{"Choose Your<br/>Connection"}
    conn -- "USB dongle" --> dongle["USB Dongle guide"]
    conn -- "WiFi" --> fw["Firmware Setup"]
    fw --> drive["First Drive"]
    dongle --> learn
    drive --> learn
    learn --> cam["Optional: Camera"]
```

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
| 5 | [PC Setup](docs/ros2-setup.md) | Install ROS 2 and build this workspace |
| 6 | [Choose Your Connection](docs/connect.md) | Decide how the PC talks to the robot: USB dongle or WiFi |
| 7a | [USB Dongle](docs/dongle.md) | Flash the dongle and the robot, pair them once, and drive. No network setup. |
| 7b | [Firmware Setup](docs/firmware-setup.md), then [First Drive](docs/first-drive.md) | Put your WiFi details on the robot, start the micro-ROS agent, and drive |
| 8 | [Learn ROS 2 with MARPY](docs/learn.md) | Hands-on exercises |
| Optional | [Camera](docs/camera.md) | Add an ESP32-CAM and see video in RViz |
| Optional | [USB Dongle](docs/dongle.md) | Drive the robot through a USB dongle, with no Wi-Fi setup (new, not yet tried on hardware) |

Stuck on a step? See [Troubleshooting](docs/troubleshooting.md).

> [!NOTE]
> The USB dongle, pairing and the camera through the dongle are new and have not been tried on real hardware yet. The WiFi path is the one tested on a real robot.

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
- A way for the PC to reach the robot, which you pick in [Choose Your Connection](docs/connect.md):
  - a **USB dongle**, a second small ESP32 board that plugs into the PC, or
  - a **2.4 GHz WiFi network** that both the PC and the robot can join. A phone hotspot works well (verified on iOS). The ESP32 cannot use 5 GHz networks.

## How it fits together

```mermaid
flowchart LR
    subgraph PC["Your PC (Ubuntu 24.04, ROS 2 Jazzy)"]
        teleop["Keyboard teleop"]
        link["Link to the robot<br/>(dongle node or<br/>micro-ROS agent)"]
        odom["Odometry node"]
        rviz["RViz"]
    end
    subgraph Robot["MARPY"]
        esp["ESP32"]
        motors["Motors and encoders"]
        imu["IMU"]
    end
    teleop -- "/cmd_vel" --> link
    link <-->|"radio"| esp
    esp --> motors
    imu --> esp
    link -- "/joint_states, /imu" --> odom
    odom -- "/odom" --> rviz
```

Your keyboard produces speed commands on a ROS 2 topic called `/cmd_vel`. They travel by radio to the ESP32, which drives the motors. The ESP32 sends wheel positions and IMU readings back, and a node on the PC turns the wheel positions into an estimate of where the robot is. In simulation, Gazebo takes the place of the robot and everything else on the PC stays the same.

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
│   ├── ros2-setup.md        ← Install ROS 2 and build the workspace
│   ├── connect.md           ← Choose between the USB dongle and WiFi
│   ├── dongle.md            ← USB dongle: flash, pair and drive
│   ├── pairing.md           ← How pairing works, and every pairing situation
│   ├── firmware-setup.md    ← WiFi: flash the ESP32
│   ├── first-drive.md       ← WiFi: connect to the robot and drive it
│   ├── simulation.md        ← Run MARPY in Gazebo
│   ├── learn.md             ← Hands-on ROS 2 exercises
│   ├── camera.md            ← Optional ESP32-CAM
│   ├── troubleshooting.md   ← Fixes for common problems
│   └── images/              ← Photos and diagrams
├── src/
│   ├── marpy_description/   ← Robot model (URDF), meshes, Gazebo world, RViz config
│   ├── marpy_localization/  ← Wheel odometry node
│   ├── marpy_cam_bridge/    ← Turns the camera's video stream into a ROS 2 image topic
│   ├── marpy_dongle/        ← PC side of the USB dongle link
│   └── marpy_bringup/       ← Launch files for the simulation and the real robot
└── docker/
    ├── docker-compose.yml   ← micro-ROS agent and a ROS 2 development container
    ├── Dockerfile           ← ROS 2 Jazzy development environment
    └── entrypoint.sh
```

## Firmware repositories

The programs that run on the robot's microcontrollers live in two separate repositories:

- **[marpy_firmware](https://github.com/LevinTamir/marpy_firmware)**: the ESP32 drive controller. It controls the motors, reads the encoders and the IMU, and talks to the PC through the dongle or over WiFi with micro-ROS. The firmware for the USB dongle is in the same repository.
- **[marpy_cam_firmware](https://github.com/LevinTamir/marpy_cam_firmware)** *(optional)*: the ESP32-CAM. It sends video through the dongle or over WiFi, and the PC publishes it as a ROS 2 image topic.

## Contributing

Contributions are welcome. If something in these guides confused you, that is a bug in the documentation, so please open an issue and say where you got stuck. If you build a MARPY, open an issue with photos so everyone can see it.

## License

MIT. See [LICENSE](LICENSE).
