"""Unit tests for the odometry math. Run with: pytest src/marpy_localization"""

import math

import pytest

from marpy_localization.diff_drive import DiffDriveOdometry

RADIUS = 0.033
SEPARATION = 0.116


@pytest.fixture
def odom():
    odometry = DiffDriveOdometry(RADIUS, SEPARATION)
    assert odometry.update(0.0, 0.0) is None  # first reading only primes it
    return odometry


def test_first_reading_does_not_move_the_robot():
    odometry = DiffDriveOdometry(RADIUS, SEPARATION)
    # Encoders rarely start at zero; the first value must not count as motion.
    assert odometry.update(123.0, -45.0) is None
    assert (odometry.x, odometry.y, odometry.theta) == (0.0, 0.0, 0.0)


def test_straight_line(odom):
    # One full turn of both wheels moves the robot one wheel circumference.
    step = odom.update(2 * math.pi, 2 * math.pi)
    assert step.distance == pytest.approx(2 * math.pi * RADIUS)
    assert step.delta_theta == pytest.approx(0.0)
    assert odom.x == pytest.approx(2 * math.pi * RADIUS)
    assert odom.y == pytest.approx(0.0)
    assert odom.theta == pytest.approx(0.0)


def test_reverse(odom):
    odom.update(-1.0, -1.0)
    assert odom.x == pytest.approx(-RADIUS)
    assert odom.theta == pytest.approx(0.0)


def test_spin_in_place(odom):
    # Wheels turning in opposite directions rotate the robot on the spot.
    # Each wheel must roll a quarter of the circle of diameter SEPARATION
    # for the robot to turn 90 degrees to the left.
    wheel_angle = (math.pi / 2) * (SEPARATION / 2) / RADIUS
    step = odom.update(-wheel_angle, wheel_angle)
    assert step.distance == pytest.approx(0.0)
    assert odom.theta == pytest.approx(math.pi / 2)
    assert odom.x == pytest.approx(0.0)
    assert odom.y == pytest.approx(0.0)


def test_turn_then_drive(odom):
    wheel_angle = (math.pi / 2) * (SEPARATION / 2) / RADIUS
    odom.update(-wheel_angle, wheel_angle)           # face +y
    odom.update(-wheel_angle + 1.0, wheel_angle + 1.0)  # drive forward
    assert odom.x == pytest.approx(0.0, abs=1e-9)
    assert odom.y == pytest.approx(RADIUS)


def test_full_circle_returns_to_start(odom):
    # Drive a left-hand circle in many small steps: right wheel faster.
    left, right = 0.0, 0.0
    steps = 2000
    turn_radius = 0.5
    left_total = 2 * math.pi * (turn_radius - SEPARATION / 2) / RADIUS
    right_total = 2 * math.pi * (turn_radius + SEPARATION / 2) / RADIUS
    for _ in range(steps):
        left += left_total / steps
        right += right_total / steps
        odom.update(left, right)
    assert odom.theta == pytest.approx(2 * math.pi)
    assert odom.x == pytest.approx(0.0, abs=1e-6)
    assert odom.y == pytest.approx(0.0, abs=1e-6)


def test_rejects_invalid_geometry():
    with pytest.raises(ValueError):
        DiffDriveOdometry(wheel_radius=0.0, wheel_separation=SEPARATION)
    with pytest.raises(ValueError):
        DiffDriveOdometry(wheel_radius=RADIUS, wheel_separation=-1.0)
