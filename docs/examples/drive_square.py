#!/usr/bin/env python3
"""Drive MARPY in a square by sending velocity commands.

This is the example for exercise 7 in docs/learn.md. It works with the
simulation and with the real robot. Run it with:

    python3 drive_square.py
"""

import time

import rclpy
from geometry_msgs.msg import Twist

# Change these numbers and run the script again to see what happens.
FORWARD_SPEED = 0.5   # sent as linear.x (forward speed)
TURN_SPEED = 1.0      # sent as angular.z (turning speed, positive = left)
SIDE_SECONDS = 2.0    # how long to drive along each side
TURN_SECONDS = 1.6    # how long to turn at each corner


def main():
    rclpy.init()
    node = rclpy.create_node("drive_square")
    publisher = node.create_publisher(Twist, "/cmd_vel", 10)

    def drive(forward, turn, seconds):
        """Send the same command 10 times per second for `seconds`."""
        msg = Twist()
        msg.linear.x = forward
        msg.angular.z = turn
        end_time = time.time() + seconds
        while time.time() < end_time:
            publisher.publish(msg)
            time.sleep(0.1)

    try:
        # Give ROS 2 a moment to connect this node to the robot.
        time.sleep(1.0)

        for side in range(4):
            node.get_logger().info(f"Side {side + 1}: forward")
            drive(FORWARD_SPEED, 0.0, SIDE_SECONDS)
            node.get_logger().info(f"Side {side + 1}: turn")
            drive(0.0, TURN_SPEED, TURN_SECONDS)
    except KeyboardInterrupt:
        pass
    finally:
        # Always finish with a stop command.
        drive(0.0, 0.0, 0.5)
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
