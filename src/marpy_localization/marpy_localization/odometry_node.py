"""Compute differential-drive odometry from wheel joint states.

Subscribes to /joint_states (published by the ESP32 or Gazebo) and produces:
  - /odom       (nav_msgs/Odometry)
  - /odom_path  (nav_msgs/Path): the route the robot has travelled
  - odom -> base_footprint TF

This node is used in both simulation and real hardware so the data
pipeline is identical. The math itself lives in diff_drive.py.

Parameters:
  - wheel_radius      (m)  default 0.033
  - wheel_separation  (m)  default 0.116
  - max_path_poses         default 2000, oldest poses are dropped beyond this
"""

import math
from collections import deque

import rclpy
from geometry_msgs.msg import PoseStamped, Quaternion, TransformStamped
from nav_msgs.msg import Odometry, Path
from rclpy.node import Node
from rclpy.time import Time
from sensor_msgs.msg import JointState
from tf2_ros import TransformBroadcaster

from marpy_localization.diff_drive import (
    DEFAULT_WHEEL_RADIUS,
    DEFAULT_WHEEL_SEPARATION,
    DiffDriveOdometry,
)

ODOM_FRAME = "odom"
BASE_FRAME = "base_footprint"
LEFT_WHEEL_JOINT = "left_wheel_joint"
RIGHT_WHEEL_JOINT = "right_wheel_joint"


def yaw_to_quaternion(yaw: float) -> Quaternion:
    """Convert a yaw angle (radians) to a Quaternion message."""
    q = Quaternion()
    q.z = math.sin(yaw / 2.0)
    q.w = math.cos(yaw / 2.0)
    return q


class OdometryNode(Node):
    def __init__(self):
        super().__init__("odometry_node")

        self.declare_parameter("wheel_radius", DEFAULT_WHEEL_RADIUS)
        self.declare_parameter("wheel_separation", DEFAULT_WHEEL_SEPARATION)
        self.declare_parameter("max_path_poses", 2000)

        self.odometry = DiffDriveOdometry(
            wheel_radius=self.get_parameter("wheel_radius").value,
            wheel_separation=self.get_parameter("wheel_separation").value,
        )
        self.prev_time = None

        # Keep only the most recent poses so the path message does not grow
        # forever while the robot drives around.
        self.path_poses = deque(maxlen=self.get_parameter("max_path_poses").value)

        self.odom_pub = self.create_publisher(Odometry, "/odom", 10)
        self.path_pub = self.create_publisher(Path, "/odom_path", 10)
        self.tf_broadcaster = TransformBroadcaster(self)

        self.create_subscription(JointState, "/joint_states", self.joint_states_cb, 10)

        self.get_logger().info(
            f"Odometry node started (wheel_radius={self.odometry.wheel_radius} m, "
            f"wheel_separation={self.odometry.wheel_separation} m)"
        )

    def joint_states_cb(self, msg: JointState):
        try:
            left_pos = msg.position[msg.name.index(LEFT_WHEEL_JOINT)]
            right_pos = msg.position[msg.name.index(RIGHT_WHEEL_JOINT)]
        except (ValueError, IndexError):
            # Message does not carry both wheels; nothing to do.
            return

        # Use the message stamp so odom->base_footprint shares a timeline with
        # the wheel TFs that robot_state_publisher derives from this same
        # /joint_states message. Otherwise the chain mixes ESP32 and PC clocks
        # and RViz renders the wheels detaching/snapping back to base_link.
        now = Time.from_msg(msg.header.stamp)

        step = self.odometry.update(left_pos, right_pos)
        prev_time, self.prev_time = self.prev_time, now
        if step is None:
            # First message: we need a previous reading to compute deltas.
            return

        dt_sec = (now - prev_time).nanoseconds * 1e-9
        if dt_sec <= 0.0:
            return

        stamp = now.to_msg()
        orientation = yaw_to_quaternion(self.odometry.theta)

        odom = Odometry()
        odom.header.stamp = stamp
        odom.header.frame_id = ODOM_FRAME
        odom.child_frame_id = BASE_FRAME
        odom.pose.pose.position.x = self.odometry.x
        odom.pose.pose.position.y = self.odometry.y
        odom.pose.pose.orientation = orientation
        odom.twist.twist.linear.x = step.distance / dt_sec
        odom.twist.twist.angular.z = step.delta_theta / dt_sec
        self.odom_pub.publish(odom)

        pose_stamped = PoseStamped()
        pose_stamped.header = odom.header
        pose_stamped.pose = odom.pose.pose
        self.path_poses.append(pose_stamped)

        path = Path()
        path.header = odom.header
        path.poses = list(self.path_poses)
        self.path_pub.publish(path)

        tf = TransformStamped()
        tf.header = odom.header
        tf.child_frame_id = BASE_FRAME
        tf.transform.translation.x = self.odometry.x
        tf.transform.translation.y = self.odometry.y
        tf.transform.rotation = orientation
        self.tf_broadcaster.sendTransform(tf)


def main(args=None):
    rclpy.init(args=args)
    node = OdometryNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
