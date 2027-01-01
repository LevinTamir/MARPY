"""One launch file for MARPY, real or simulated.

  ros2 launch marpy_bringup marpy.launch.py

With the default mode:=auto it looks for the MARPY USB dongle:

  - dongle plugged in  -> drive the real robot through the dongle
  - no dongle          -> start the Gazebo simulation (the robot's digital twin)

Either way you get the same topics (/cmd_vel, /joint_states, /imu, /odom) and
the same RViz view, so anything you build against the simulation runs on the
real robot unchanged, and the other way round.

Force a mode with:

  mode:=dongle   real robot through the USB dongle (waits for it to be plugged in)
  mode:=wifi     real robot over WiFi + micro-ROS (start the agent yourself)
  mode:=sim      Gazebo simulation

Other arguments:

  robot_id:=A1B2C3   which robot to use when several are switched on
  port:=/dev/ttyACM0 dongle serial device, if auto-detection picks the wrong one

Teleop is launched separately from another terminal:
  ros2 run teleop_twist_keyboard teleop_twist_keyboard
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    IncludeLaunchDescription,
    LogInfo,
    OpaqueFunction,
)
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration

MODES = ("auto", "dongle", "wifi", "sim")


def _include(package, launch_file, arguments=None):
    path = os.path.join(get_package_share_directory(package), "launch", launch_file)
    return IncludeLaunchDescription(
        PythonLaunchDescriptionSource(path),
        launch_arguments=(arguments or {}).items(),
    )


def _choose_mode(context):
    mode = LaunchConfiguration("mode").perform(context)
    port = LaunchConfiguration("port").perform(context)
    robot_id = LaunchConfiguration("robot_id").perform(context)

    if mode not in MODES:
        raise RuntimeError(f"mode:={mode} is not one of {', '.join(MODES)}")

    actions = []
    if mode == "auto":
        # Imported here so mode:=sim and mode:=wifi work without pyserial.
        from marpy_dongle.serial_link import DongleLink, find_dongle

        if port:
            link = DongleLink.open(port)
            found = port if link else None
            if link:
                link.close()
        else:
            found = find_dongle()
        if found:
            mode, port = "dongle", found
            actions.append(LogInfo(msg=f"[marpy] Dongle found on {found}: using the real robot."))
        else:
            mode = "sim"
            actions.append(LogInfo(
                msg="[marpy] No dongle found: starting the Gazebo simulation. "
                    "(Plug the dongle in and relaunch to drive the real robot.)"))

    if mode == "sim":
        actions.append(_include("marpy_bringup", "sim.launch.py"))
    else:
        if mode == "dongle":
            actions.append(_include("marpy_dongle", "dongle.launch.py",
                                    {"port": port, "robot_id": robot_id}))
            # The dongle bridge already publishes the camera topics, so the
            # WiFi camera bridge must stay off or both would publish at once.
            actions.append(_include("marpy_bringup", "real.launch.py",
                                    {"camera": "false"}))
        else:
            actions.append(_include("marpy_bringup", "real.launch.py"))
    return actions


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument(
            "mode", default_value="auto", choices=list(MODES),
            description="auto = real robot if the USB dongle is plugged in, else simulation",
        ),
        DeclareLaunchArgument(
            "port", default_value="",
            description="Dongle serial device. Empty = find it automatically.",
        ),
        DeclareLaunchArgument(
            "robot_id", default_value="",
            description="Robot to talk to (end of its MAC address). Empty = first robot heard.",
        ),
        OpaqueFunction(function=_choose_mode),
    ])
