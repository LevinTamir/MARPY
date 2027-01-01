"""Start Gazebo with the MARPY robot in it.

Starts:
  - Gazebo (gz sim) with the chosen world
  - robot_state_publisher (publishes the robot's TF tree from the URDF)
  - a spawner that puts the robot into the world
  - ros_gz_bridge, which copies topics between Gazebo and ROS 2

Most users want marpy_bringup/sim.launch.py, which includes this file and
adds odometry and RViz.
"""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    IncludeLaunchDescription,
    SetEnvironmentVariable,
)
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import (
    Command,
    LaunchConfiguration,
    PathJoinSubstitution,
    PythonExpression,
)
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    pkg_dir = get_package_share_directory("marpy_description")

    model_arg = DeclareLaunchArgument(
        name="model",
        default_value=os.path.join(pkg_dir, "urdf", "marpy.xacro"),
        description="Absolute path to robot xacro file",
    )

    world_name_arg = DeclareLaunchArgument(
        name="world_name",
        default_value="empty",
        description="Gazebo world file name (without .sdf extension)",
    )

    world_path = PathJoinSubstitution([
        pkg_dir,
        "worlds",
        PythonExpression(
            ["'", LaunchConfiguration("world_name"), "' + '.sdf'"]
        ),
    ])

    # Gazebo resolves package://marpy_description/... mesh paths by looking
    # for a "marpy_description" folder under GZ_SIM_RESOURCE_PATH.
    gazebo_resource_path = SetEnvironmentVariable(
        "GZ_SIM_RESOURCE_PATH",
        os.path.dirname(pkg_dir),
    )

    robot_description = ParameterValue(
        Command(["xacro ", LaunchConfiguration("model")]),
        value_type=str,
    )

    robot_state_publisher = Node(
        package="robot_state_publisher",
        executable="robot_state_publisher",
        parameters=[{"robot_description": robot_description, "use_sim_time": True}],
    )

    gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource([
            os.path.join(
                get_package_share_directory("ros_gz_sim"), "launch", "gz_sim.launch.py"
            ),
        ]),
        launch_arguments={"gz_args": PythonExpression(["'", world_path, " -v 4 -r'"])}.items(),
    )

    spawn_entity = Node(
        package="ros_gz_sim",
        executable="create",
        output="screen",
        arguments=[
            "-topic", "robot_description",
            "-name", "marpy",
            "-x", "0.0",
            "-y", "0.0",
            "-z", "0.05",
        ],
    )

    gz_bridge = Node(
        package="ros_gz_bridge",
        executable="parameter_bridge",
        # Syntax: <topic>@<ROS type><direction><Gazebo type>
        #   "[" = Gazebo -> ROS,  "]" = ROS -> Gazebo
        # /odom and /tf are deliberately not bridged: marpy_localization
        # computes them from /joint_states, exactly as on the real robot.
        arguments=[
            "/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock",
            "/cmd_vel@geometry_msgs/msg/Twist]gz.msgs.Twist",
            "/joint_states@sensor_msgs/msg/JointState[gz.msgs.Model",
            "/imu@sensor_msgs/msg/Imu[gz.msgs.IMU",
        ],
        output="screen",
    )

    return LaunchDescription([
        model_arg,
        world_name_arg,
        gazebo_resource_path,
        robot_state_publisher,
        gazebo,
        spawn_entity,
        gz_bridge,
    ])
