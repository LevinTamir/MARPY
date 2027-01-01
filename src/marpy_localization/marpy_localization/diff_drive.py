"""Differential-drive odometry math, with no ROS dependencies.

Keeping the math separate from the ROS node makes it easy to read, reuse,
and unit-test (see test/test_diff_drive.py).

A differential-drive robot has two wheels on a common axis. If we know how
far each wheel rolled since the last reading, we can work out how far the
robot moved and how much it turned:

    distance travelled  ds     = (d_right + d_left) / 2
    heading change      dtheta = (d_right - d_left) / wheel_separation

Adding up those small steps over time gives the robot's pose (x, y, theta)
relative to where it started. This is called "dead reckoning".
"""

import math
from dataclasses import dataclass

# Robot geometry defaults. These must match the URDF
# (marpy_description/urdf/marpy.xacro) and the firmware (src/motors.cpp).
DEFAULT_WHEEL_RADIUS = 0.033      # metres
DEFAULT_WHEEL_SEPARATION = 0.116  # metres, distance between wheel centres


@dataclass
class OdometryStep:
    """Motion of the robot between two consecutive wheel readings."""

    distance: float     # metres travelled along the robot's heading
    delta_theta: float  # radians turned (positive = counter-clockwise)


class DiffDriveOdometry:
    """Integrate wheel rotations into a 2D pose (x, y, theta)."""

    def __init__(
        self,
        wheel_radius: float = DEFAULT_WHEEL_RADIUS,
        wheel_separation: float = DEFAULT_WHEEL_SEPARATION,
    ):
        if wheel_radius <= 0.0 or wheel_separation <= 0.0:
            raise ValueError("wheel_radius and wheel_separation must be positive")

        self.wheel_radius = wheel_radius
        self.wheel_separation = wheel_separation

        self.x = 0.0
        self.y = 0.0
        self.theta = 0.0

        self._prev_left = None
        self._prev_right = None

    def update(self, left_pos: float, right_pos: float) -> OdometryStep | None:
        """Feed the latest wheel angles (radians) and update the pose.

        Returns the step that was applied, or None on the very first call
        (one reading is not enough to know how far the wheels moved).
        """
        if self._prev_left is None:
            self._prev_left = left_pos
            self._prev_right = right_pos
            return None

        # Wheel angle change (rad) * radius (m) = distance rolled (m).
        d_left = (left_pos - self._prev_left) * self.wheel_radius
        d_right = (right_pos - self._prev_right) * self.wheel_radius
        self._prev_left = left_pos
        self._prev_right = right_pos

        distance = (d_right + d_left) / 2.0
        delta_theta = (d_right - d_left) / self.wheel_separation

        # Move along the average heading of this step (midpoint integration),
        # which is more accurate than using the heading at the start.
        mid_heading = self.theta + delta_theta / 2.0
        self.x += distance * math.cos(mid_heading)
        self.y += distance * math.sin(mid_heading)
        self.theta += delta_theta

        return OdometryStep(distance, delta_theta)
