"""Exercise the bridge node's logic against a fake dongle.

ROS itself is replaced by minimal stand-ins so this runs anywhere (CI, a
laptop without ROS). It checks the wiring between topics and radio
messages, not rclpy.
"""

import importlib
import sys
import time
import types

import pytest

from fake_dongle import ROBOT_MAC, FakeDongle
from marpy_dongle import protocol


class _Msg:
    """Attribute bag that creates nested fields on first access."""

    def __init__(self, **kwargs):
        self.__dict__.update(kwargs)

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        value = [0.0] * 9 if name.endswith("covariance") else _Msg()
        setattr(self, name, value)
        return value


class _Publisher:
    def __init__(self):
        self.messages = []

    def publish(self, msg):
        self.messages.append(msg)


class _Logger:
    def __init__(self):
        self.lines = []

    def info(self, text):
        self.lines.append(("info", text))

    def warn(self, text):
        self.lines.append(("warn", text))


class _Node:
    params = {}

    def __init__(self, name):
        self.publishers, self.subscriptions, self.timers = {}, {}, []
        self._logger = _Logger()

    def declare_parameter(self, name, default):
        self._declared = getattr(self, "_declared", {})
        self._declared[name] = _Node.params.get(name, default)

    def get_parameter(self, name):
        return types.SimpleNamespace(value=self._declared[name])

    def create_publisher(self, msg_type, topic, qos):
        self.publishers[topic] = _Publisher()
        return self.publishers[topic]

    def create_subscription(self, msg_type, topic, callback, qos):
        self.subscriptions[topic] = callback

    def create_service(self, srv_type, name, callback):
        self.services = getattr(self, "services", {})
        self.services[name] = callback

    def create_timer(self, period, callback):
        self.timers.append((period, callback))

    def get_logger(self):
        return self._logger

    def get_clock(self):
        stamp = types.SimpleNamespace(to_msg=lambda: "stamp")
        return types.SimpleNamespace(now=lambda: stamp)


@pytest.fixture
def bridge_module(monkeypatch):
    def module(name, **attrs):
        mod = types.ModuleType(name)
        mod.__dict__.update(attrs)
        monkeypatch.setitem(sys.modules, name, mod)
        return mod

    def msg_class(name):
        return type(name, (_Msg,), {})

    module("rclpy")
    module("rclpy.node", Node=_Node)
    status = msg_class("DiagnosticStatus")
    status.OK, status.WARN, status.ERROR = 0, 1, 2
    module("diagnostic_msgs")
    module("diagnostic_msgs.msg", DiagnosticArray=msg_class("DiagnosticArray"),
           DiagnosticStatus=status, KeyValue=msg_class("KeyValue"))
    module("geometry_msgs")
    module("geometry_msgs.msg", Twist=msg_class("Twist"))
    module("sensor_msgs")
    module("sensor_msgs.msg", Imu=msg_class("Imu"), JointState=msg_class("JointState"),
           CompressedImage=msg_class("CompressedImage"), Image=msg_class("Image"))
    module("std_msgs")
    module("std_msgs.msg", Float32MultiArray=msg_class("Float32MultiArray"))
    module("std_srvs")
    module("std_srvs.srv", Trigger=msg_class("Trigger"))

    monkeypatch.delitem(sys.modules, "marpy_dongle.bridge_node", raising=False)
    return importlib.import_module("marpy_dongle.bridge_node")


def _run(node, seconds):
    """Fire the node's timers roughly like the ROS executor would."""
    start = time.monotonic()
    last = {id(cb): start for _, cb in node.timers}
    while time.monotonic() - start < seconds:
        now = time.monotonic()
        for period, callback in node.timers:
            if now - last[id(callback)] >= period:
                last[id(callback)] = now
                callback()
        time.sleep(0.002)


def _diagnostics(node):
    status = node.publishers["/diagnostics"].messages[-1].status[0]
    return status, {kv.key: kv.value for kv in status.values}


def test_bridge_end_to_end(bridge_module):
    fake = FakeDongle()
    _Node.params = {"port": fake.device}
    try:
        node = bridge_module.DongleBridge()
        _run(node, 1.3)

        joint = node.publishers["/joint_states"].messages
        imu = node.publishers["/imu"].messages
        assert len(joint) >= 15 and len(imu) >= 15
        assert joint[-1].name == ["left_wheel_joint", "right_wheel_joint"]
        assert joint[-1].position == [1.0, 2.0]
        assert joint[-1].velocity == [0.5, -0.5]
        assert imu[-1].header.frame_id == "imu_link"
        assert imu[-1].linear_acceleration.z == pytest.approx(9.8)
        assert imu[-1].angular_velocity.x == pytest.approx(0.01)
        assert imu[-1].orientation_covariance[0] == -1.0

        status, values = _diagnostics(node)
        assert status.level == 0 and status.message == "Connected"
        assert values["robot_id"] == "A1B2C3"
        assert values["packet_loss_percent"] == "0.0"
        assert values["rssi_at_dongle_dbm"] == "-40"
        assert values["rssi_at_robot_dbm"] == "-42"
        assert values["robot_imu_ok"] == "True"

        twist = _Msg()
        twist.linear.x, twist.angular.z = 0.15, 0.5
        node.subscriptions["/cmd_vel"](twist)
        node.subscriptions["/pid_gains"](_Msg(data=[200.0, 100.0]))
        _run(node, 0.5)

        sent = fake.sent_to_robot
        assert all(f.addr == ROBOT_MAC for f in sent)
        cmd = [f for f in sent if f.type == protocol.MSG_CMD_VEL]
        assert cmd and cmd[0].payload == protocol.pack_cmd_vel(0.15, 0.5)
        gains = [f for f in sent if f.type == protocol.MSG_PID_GAINS]
        assert gains and gains[0].payload == protocol.pack_pid_gains(200.0, 100.0, 0.0)
        assert sum(f.type == protocol.MSG_HEARTBEAT for f in sent) >= 3
    finally:
        fake.close()


def test_bridge_ignores_other_robots(bridge_module):
    fake = FakeDongle()
    _Node.params = {"port": fake.device, "robot_id": "ffffff"}
    try:
        node = bridge_module.DongleBridge()
        _run(node, 1.2)
        assert node.publishers["/joint_states"].messages == []
        assert fake.sent_to_robot == []
        status, _ = _diagnostics(node)
        assert status.message == "No robot in range"
        assert any("ignoring it" in text for _, text in node.get_logger().lines)
    finally:
        fake.close()


def test_bridge_waits_for_dongle_and_reports_robot_loss(bridge_module):
    _Node.params = {"port": "/dev/marpy_test_no_such_port"}
    node = bridge_module.DongleBridge()
    _run(node, 1.1)
    status, _ = _diagnostics(node)
    assert status.level == 2 and status.message == "Dongle not connected"

    # Dongle appears later (hot-plug); then the robot goes silent.
    fake = FakeDongle()
    node._port_param = fake.device
    try:
        _run(node, 2.3)
        assert _diagnostics(node)[0].message == "Connected"
        fake.telemetry = False
        _run(node, 3.2)
        assert _diagnostics(node)[0].message == "No robot in range"
        assert any("No data from the robot" in text for _, text in node.get_logger().lines)
    finally:
        fake.close()


def test_new_dongle_pairs_automatically_then_streams(bridge_module):
    fake = FakeDongle(paired=False)
    _Node.params = {"port": fake.device}
    try:
        node = bridge_module.DongleBridge()
        _run(node, 1.3)
        assert fake.pairing_requests == [60]
        lines = [text for _, text in node.get_logger().lines]
        assert any("hold it within about 20 cm" in text for text in lines)
        assert any("Paired robot A1B2C3" in text for text in lines)
        assert len(node.publishers["/joint_states"].messages) >= 10
    finally:
        fake.close()


def test_pair_and_forget_services(bridge_module):
    fake = FakeDongle()
    _Node.params = {"port": fake.device}
    try:
        node = bridge_module.DongleBridge()
        _run(node, 0.6)
        assert fake.pairing_requests == []          # already paired: no auto pairing

        response = node.services["~/forget"](None, _Msg())
        assert response.success
        _run(node, 0.3)
        assert fake.forgets == 1

        response = node.services["~/pair"](None, _Msg())
        assert response.success
        _run(node, 0.6)
        assert fake.pairing_requests == [60]
        assert any("Paired robot" in text for _, text in node.get_logger().lines)
    finally:
        fake.close()


def test_pair_service_without_dongle(bridge_module):
    _Node.params = {"port": "/dev/marpy_test_no_such_port"}
    node = bridge_module.DongleBridge()
    response = node.services["~/pair"](None, _Msg())
    assert not response.success and response.message == "No dongle connected."


def test_camera_pictures_are_reassembled_and_published(bridge_module):
    fake = FakeDongle()
    _Node.params = {"port": fake.device}
    good = bytes(range(256)) * 20 + b"tail"          # 5124 bytes, includes zeros
    try:
        node = bridge_module.DongleBridge()
        _run(node, 0.5)
        fake.send_picture(good, frame_id=1)
        fake.send_picture(good, frame_id=2, skip_chunk=3)   # damaged on the way
        fake.send_picture(b"second" * 100, frame_id=3)
        _run(node, 1.3)

        pictures = node.publishers["/camera/image_raw/compressed"].messages
        assert [m.data for m in pictures] == [good, b"second" * 100]
        assert pictures[0].format == "jpeg"
        assert pictures[0].header.frame_id == "camera_optical_frame"
        _, values = _diagnostics(node)
        assert values["camera_frames_dropped"] == "1"
        # Telemetry keeps flowing next to the video.
        assert len(node.publishers["/joint_states"].messages) >= 15
    finally:
        fake.close()


def test_camera_picture_is_decoded_and_rotated(bridge_module):
    cv2 = pytest.importorskip("cv2")
    np = pytest.importorskip("numpy")
    fake = FakeDongle()
    _Node.params = {"port": fake.device}
    picture = np.zeros((240, 320, 3), np.uint8)
    picture[:, :160] = (0, 0, 255)
    jpeg = cv2.imencode(".jpg", picture)[1].tobytes()
    try:
        node = bridge_module.DongleBridge()
        _run(node, 0.4)
        fake.send_picture(jpeg)
        _run(node, 0.6)
        out = node.publishers["/camera/image_raw"].messages
        assert len(out) == 1
        # 320x240 turned by the default 90 degrees becomes 240 wide, 320 high.
        assert (out[0].height, out[0].width) == (320, 240)
        assert (out[0].encoding, out[0].step) == ("bgr8", 720)
        assert len(out[0].data) == 320 * 240 * 3
    finally:
        fake.close()
