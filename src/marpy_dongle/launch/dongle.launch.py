"""Start only the dongle bridge (robot topics over the MARPY USB dongle).

  ros2 launch marpy_dongle dongle.launch.py
  ros2 launch marpy_dongle dongle.launch.py robot_id:=A1B2C3

Most people want `ros2 launch marpy_bringup marpy.launch.py` instead, which
also starts odometry and RViz.
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument(
            "port", default_value="",
            description="Serial device of the dongle, e.g. /dev/ttyACM0. "
                        "Empty = find it automatically.",
        ),
        DeclareLaunchArgument(
            "robot_id", default_value="",
            description="Robot to talk to (end of its MAC address, e.g. A1B2C3). "
                        "Empty = the first robot heard.",
        ),
        Node(
            package="marpy_dongle",
            executable="bridge",
            name="marpy_dongle",
            output="screen",
            parameters=[{
                # value_type=str stops launch from turning an ID such as
                # "123456" into an integer.
                "port": ParameterValue(LaunchConfiguration("port"), value_type=str),
                "robot_id": ParameterValue(LaunchConfiguration("robot_id"), value_type=str),
            }],
        ),
    ])
