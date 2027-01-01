"""Launch MARPY on real hardware.

Assumes the micro-ROS agent is already running:
  docker run -it --rm --net=host microros/micro-ros-agent:jazzy udp4 --port 8888 -v6

The base ESP32 firmware handles /cmd_vel, /joint_states, and /imu over micro-ROS.
The cam ESP32 serves MJPEG over plain HTTP at http://marpy-cam.local/stream;
the marpy_cam_bridge node pulls that stream and republishes /camera/image_raw.

This launch file starts:
  - robot_state_publisher (URDF TFs)
  - odometry_node (computes /odom + odom->base_footprint TF from /joint_states)
  - marpy_cam_bridge (HTTP MJPEG -> sensor_msgs/Image), unless camera:=false
  - rviz2 (visualization, using the same config as the sim launch)

The camera is optional. If your robot has none:
  ros2 launch marpy_bringup real.launch.py camera:=false

Teleop is launched separately from another terminal:
  ros2 run teleop_twist_keyboard teleop_twist_keyboard
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import Command, LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    pkg_dir = get_package_share_directory("marpy_description")

    model_arg = DeclareLaunchArgument(
        name="model",
        default_value=os.path.join(pkg_dir, "urdf", "marpy.xacro"),
        description="Absolute path to robot xacro file",
    )

    camera_arg = DeclareLaunchArgument(
        name="camera",
        default_value="true",
        description="Start the ESP32-CAM bridge. Set to false if the robot has no camera",
    )

    stream_url_arg = DeclareLaunchArgument(
        name="stream_url",
        # mDNS name, so the bridge survives the cam's IP changing between
        # networks. On networks that don't resolve .local (some travel
        # routers), pass stream_url:=http://<cam-ip>:81/stream
        default_value="http://marpy-cam.local:81/stream",
        description="URL of the ESP32-CAM MJPEG stream",
    )

    robot_description = ParameterValue(
        Command(["xacro ", LaunchConfiguration("model")]),
        value_type=str,
    )

    robot_state_publisher = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        parameters=[{"robot_description": robot_description}],
    )

    odometry_node = Node(
        package="marpy_localization",
        executable="odometry_node",
        name="odometry_node",
        output="screen",
    )

    cam_bridge = Node(
        package="marpy_cam_bridge",
        executable="mjpeg_bridge",
        name="marpy_cam_bridge",
        output="screen",
        condition=IfCondition(LaunchConfiguration("camera")),
        parameters=[{
            "stream_url": LaunchConfiguration("stream_url"),
            "topic": "/camera/image_raw",
            "frame_id": "camera_optical_frame",
        }],
    )

    rviz = Node(
        package="rviz2",
        executable="rviz2",
        name="rviz2",
        output="screen",
        arguments=["-d", os.path.join(pkg_dir, "rviz", "display.rviz")],
    )

    return LaunchDescription([
        model_arg,
        camera_arg,
        stream_url_arg,
        robot_state_publisher,
        odometry_node,
        cam_bridge,
        rviz,
    ])
