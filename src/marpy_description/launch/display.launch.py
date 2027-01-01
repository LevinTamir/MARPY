"""Show the MARPY robot model in RViz, without a robot or a simulation.

A quick way to inspect the URDF. Starts:
  - robot_state_publisher (publishes the robot's TF tree from the URDF)
  - joint_state_publisher_gui (sliders that stand in for the wheel encoders,
    so the wheel TFs exist and the wheels are drawn)
  - rviz2

To drive the robot use marpy_bringup instead (sim.launch.py or real.launch.py).
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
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

    robot_description = ParameterValue(
        Command(["xacro ", LaunchConfiguration("model")]),
        value_type=str,
    )

    robot_state_publisher = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        parameters=[{"robot_description": robot_description}],
    )

    joint_state_publisher_gui = Node(
        package="joint_state_publisher_gui",
        executable="joint_state_publisher_gui",
    )

    rviz = Node(
        package="rviz2",
        executable="rviz2",
        name="rviz2",
        output="screen",
        arguments=[
            "-d", os.path.join(pkg_dir, "rviz", "display.rviz"),
            # The shared RViz config uses the "odom" fixed frame, which only
            # exists when the odometry node runs. Here nothing publishes it,
            # so view the model relative to its own base frame instead.
            "-f", "base_footprint",
        ],
    )

    return LaunchDescription([
        model_arg,
        robot_state_publisher,
        joint_state_publisher_gui,
        rviz,
    ])
