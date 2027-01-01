"""ROS 2 bridge for the MARPY USB dongle.

Plug the dongle into the PC, switch the robot on, and this node makes the
robot appear as ordinary ROS 2 topics. No WiFi setup and no micro-ROS agent.

Subscribes (PC -> robot):
  /cmd_vel      geometry_msgs/Twist
  /pid_gains    std_msgs/Float32MultiArray   [Kp, Ki, Kd]

Publishes (robot -> PC):
  /joint_states sensor_msgs/JointState       20 Hz
  /imu          sensor_msgs/Imu              50 Hz
  /diagnostics  diagnostic_msgs/DiagnosticArray  link health, 1 Hz
  /camera/image_raw/compressed  sensor_msgs/CompressedImage  JPEG, as sent by the camera
  /camera/image_raw             sensor_msgs/Image            decoded and rotated upright
                                (only if OpenCV is installed)

The camera topics appear only when a camera is paired with the dongle and
running the dongle ("push") build of the camera firmware.

Services:
  ~/pair    std_srvs/Trigger  pair a new robot or camera (hold it close to the dongle)
  ~/forget  std_srvs/Trigger  make the dongle forget every paired board

Parameters:
  port      Serial device of the dongle. Empty (default) = find it automatically.
  rotate_deg  Rotate the decoded camera image: 0, 90 (default, counter-
            clockwise), 180 or 270. The camera is mounted sideways on MARPY.
  robot_id  Which robot to talk to: the ID printed on the robot's serial
            console, i.e. the end of its MAC address such as "A1B2C3".
            Empty (default) = the first robot heard.

A robot has to be paired with the dongle once. A brand-new dongle starts
pairing by itself; after that, use the ~/pair service or
`ros2 run marpy_dongle pair`.

These are the same topics the Gazebo simulation provides, so everything
downstream (odometry, RViz, teleop, your own nodes) works unchanged with the
real robot or the simulated one.
"""

import time

import rclpy
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from geometry_msgs.msg import Twist
from rclpy.node import Node
from sensor_msgs.msg import CompressedImage, Image, Imu, JointState
from std_msgs.msg import Float32MultiArray
from std_srvs.srv import Trigger

from . import protocol
from .serial_link import DongleLink, candidate_ports

# OpenCV is only needed to decode camera pictures into /camera/image_raw.
# Everything else works without it.
try:
    import cv2
    import numpy as np
except ImportError:
    cv2 = None

POLL_PERIOD_S = 0.005        # read the serial port at 200 Hz
HEARTBEAT_PERIOD_S = 0.2     # tell the robot "the PC is here" at 5 Hz
RECONNECT_PERIOD_S = 1.0     # how often to look for an unplugged dongle
ROBOT_LOST_AFTER_S = 2.0     # no packets for this long = robot out of reach
PAIRING_SECONDS = 60


class DongleBridge(Node):
    def __init__(self):
        super().__init__("marpy_dongle")

        self.declare_parameter("port", "")
        self.declare_parameter("robot_id", "")
        self.declare_parameter("rotate_deg", 90)
        self._rotate_deg = int(self.get_parameter("rotate_deg").value)
        self._port_param = self.get_parameter("port").value
        self._robot_id_param = self.get_parameter("robot_id").value

        self._link = None            # DongleLink while a dongle is connected
        self._robot_addr = None      # MAC of the robot we talk to
        self._robot_status = None    # latest protocol.Status from it
        self._last_rx_time = 0.0     # time.monotonic() of its last packet
        self._last_rssi = 0
        self._last_seq = None
        self._rx_count = 0           # packets since the last diagnostics tick
        self._lost_count = 0
        self._robot_reachable = False
        self._warned_no_dongle = False
        self._ignored_robots = set()
        self._video = protocol.VideoAssembler()
        self._video_count = 0        # pictures since the last diagnostics tick
        self._video_seen = False

        self._joint_pub = self.create_publisher(JointState, "/joint_states", 10)
        self._imu_pub = self.create_publisher(Imu, "/imu", 10)
        self._diag_pub = self.create_publisher(DiagnosticArray, "/diagnostics", 10)
        self._jpeg_pub = self.create_publisher(
            CompressedImage, "/camera/image_raw/compressed", 10)
        self._image_pub = self.create_publisher(Image, "/camera/image_raw", 10)

        self.create_subscription(Twist, "/cmd_vel", self._on_cmd_vel, 10)
        self.create_subscription(Float32MultiArray, "/pid_gains", self._on_pid_gains, 10)

        self.create_service(Trigger, "~/pair", self._on_pair)
        self.create_service(Trigger, "~/forget", self._on_forget)

        self.create_timer(POLL_PERIOD_S, self._poll)
        self.create_timer(HEARTBEAT_PERIOD_S, self._send_heartbeat)
        self.create_timer(RECONNECT_PERIOD_S, self._connect_if_needed)
        self.create_timer(1.0, self._publish_diagnostics)

        self._connect_if_needed()

    # ---------------------------------------------------------------- dongle

    def _connect_if_needed(self):
        """Open the dongle if we don't have one (also handles re-plugging)."""
        if self._link is not None:
            return
        devices = [self._port_param] if self._port_param else candidate_ports()
        for device in devices:
            link = DongleLink.open(device)
            if link is None:
                continue
            self._link = link
            self._warned_no_dongle = False
            self.get_logger().info(
                f"Dongle connected on {device} (firmware {link.info.fw_version}, "
                f"WiFi channel {link.info.channel}). Waiting for a robot...")
            if link.info.link_version != protocol.LINK_VERSION:
                self.get_logger().warn(
                    f"Dongle speaks link protocol v{link.info.link_version} but this "
                    f"node speaks v{protocol.LINK_VERSION}. Re-flash the dongle and the "
                    "robot from the same marpy_firmware version.")
            if link.info.paired_count == 0:
                self.get_logger().info("This dongle has no robot yet.")
                self._start_pairing()
            return
        if not self._warned_no_dongle:
            self._warned_no_dongle = True
            where = self._port_param or "any USB port"
            self.get_logger().warn(
                f"No MARPY dongle found on {where}. Plug it in and I will pick it up. "
                "If it is plugged in, check that your user is in the 'dialout' group.")

    def _drop_link(self, reason):
        self.get_logger().warn(f"Dongle disconnected ({reason}). Waiting for it to come back...")
        if self._link is not None:
            self._link.close()
        self._link = None
        self._robot_reachable = False
        self._last_seq = None

    # --------------------------------------------------------------- pairing

    def _start_pairing(self) -> bool:
        if self._link is None:
            return False
        try:
            self._link.start_pairing(PAIRING_SECONDS)
        except OSError as exc:
            self._drop_link(exc)
            return False
        self.get_logger().info(
            f"Pairing for {PAIRING_SECONDS} s: switch the robot on and hold it "
            "within about 20 cm of the dongle.")
        return True

    def _on_pair(self, request, response):
        response.success = self._start_pairing()
        response.message = ("Pairing started: hold the board close to the dongle."
                            if response.success else "No dongle connected.")
        return response

    def _on_forget(self, request, response):
        response.success = False
        response.message = "No dongle connected."
        if self._link is not None:
            try:
                self._link.forget_devices()
            except OSError as exc:
                self._drop_link(exc)
                return response
            self._robot_addr = None
            self._robot_reachable = False
            self._ignored_robots.clear()
            response.success = True
            response.message = "Dongle forgot all paired boards."
            self.get_logger().info(response.message)
        return response

    def _send(self, msg_type, payload=b""):
        """Send a message to our robot. Quietly does nothing until one is known."""
        if self._link is None or self._robot_addr is None:
            return
        try:
            self._link.send(msg_type, self._robot_addr, payload)
        except OSError as exc:      # includes serial.SerialException
            self._drop_link(exc)

    # ------------------------------------------------------------ PC -> robot

    def _on_cmd_vel(self, msg: Twist):
        self._send(protocol.MSG_CMD_VEL,
                   protocol.pack_cmd_vel(msg.linear.x, msg.angular.z))

    def _on_pid_gains(self, msg: Float32MultiArray):
        gains = list(msg.data[:3]) + [0.0] * (3 - len(msg.data[:3]))
        self._send(protocol.MSG_PID_GAINS, protocol.pack_pid_gains(*gains))

    def _send_heartbeat(self):
        # Keeps the robot "owned" by this PC between /cmd_vel messages. It does
        # not move the robot: the firmware still brakes when /cmd_vel stops.
        self._send(protocol.MSG_HEARTBEAT)

    # ------------------------------------------------------------ robot -> PC

    def _poll(self):
        if self._link is None:
            return
        try:
            frames = self._link.receive()
        except OSError as exc:
            self._drop_link(exc)
            return
        for frame in frames:
            self._handle_frame(frame)

    def _accept_robot(self, addr) -> bool:
        """Decide whether a packet from ``addr`` is from 'our' robot."""
        if addr == self._robot_addr:
            return True
        if self._robot_addr is None and protocol.matches_robot_id(addr, self._robot_id_param):
            self._robot_addr = addr
            self.get_logger().info(
                f"Using robot {protocol.robot_id(addr)} (MAC {protocol.format_mac(addr)})")
            return True
        if addr not in self._ignored_robots:
            self._ignored_robots.add(addr)
            self.get_logger().info(
                f"Also hearing robot {protocol.robot_id(addr)}; ignoring it. "
                f"To use it instead, start with robot_id:={protocol.robot_id(addr)}")
        return False

    def _handle_frame(self, frame: protocol.Frame):
        if frame.type == protocol.MSG_PAIR_EVENT:
            self._link.info.paired_count += 1
            self.get_logger().info(
                f"Paired {protocol.device_kind(frame.payload)} "
                f"{protocol.robot_id(frame.addr)}. It is remembered from now on.")
            return
        if frame.type in (protocol.MSG_VIDEO_START, protocol.MSG_VIDEO_DATA,
                          protocol.MSG_VIDEO_END):
            jpeg = self._video.feed(frame)
            if jpeg is not None:
                self._publish_picture(jpeg)
            return
        if frame.type not in (protocol.MSG_JOINT_STATE, protocol.MSG_IMU, protocol.MSG_STATUS):
            return
        if not self._accept_robot(frame.addr):
            return

        # Link statistics: every packet carries a counter, so a jump means
        # packets were lost on the way.
        if self._last_seq is not None:
            self._lost_count += (frame.seq - self._last_seq - 1) & 0xFF
        self._last_seq = frame.seq
        self._rx_count += 1
        self._last_rssi = frame.rssi
        self._last_rx_time = time.monotonic()
        if not self._robot_reachable:
            self._robot_reachable = True
            self.get_logger().info("Robot link is up")

        # Messages are stamped with the PC clock on arrival. The radio delay
        # is a few milliseconds, which is fine for odometry and RViz.
        stamp = self.get_clock().now().to_msg()

        if frame.type == protocol.MSG_JOINT_STATE:
            data = protocol.unpack_joint_state(frame.payload)
            if data is None:
                return
            msg = JointState()
            msg.header.stamp = stamp
            msg.name = ["left_wheel_joint", "right_wheel_joint"]
            msg.position = [data.left_position, data.right_position]
            msg.velocity = [data.left_velocity, data.right_velocity]
            self._joint_pub.publish(msg)

        elif frame.type == protocol.MSG_IMU:
            data = protocol.unpack_imu(frame.payload)
            if data is None:
                return
            msg = Imu()
            msg.header.stamp = stamp
            msg.header.frame_id = "imu_link"
            # The raw MPU6050 gives no orientation; -1 is the ROS convention
            # for "this field is not provided".
            msg.orientation_covariance[0] = -1.0
            msg.linear_acceleration.x, msg.linear_acceleration.y, \
                msg.linear_acceleration.z = data.accel
            msg.angular_velocity.x, msg.angular_velocity.y, \
                msg.angular_velocity.z = data.gyro
            for i in (0, 4, 8):
                msg.linear_acceleration_covariance[i] = 0.01
                msg.angular_velocity_covariance[i] = 0.001
            self._imu_pub.publish(msg)

        else:  # MSG_STATUS
            self._robot_status = protocol.unpack_status(frame.payload)

    # ----------------------------------------------------------------- camera

    def _publish_picture(self, jpeg: bytes):
        if not self._video_seen:
            self._video_seen = True
            self.get_logger().info("Camera video is arriving through the dongle")
        self._video_count += 1
        stamp = self.get_clock().now().to_msg()

        compressed = CompressedImage()
        compressed.header.stamp = stamp
        compressed.header.frame_id = "camera_optical_frame"
        compressed.format = "jpeg"
        compressed.data = jpeg
        self._jpeg_pub.publish(compressed)

        if cv2 is None:
            return
        picture = cv2.imdecode(np.frombuffer(jpeg, dtype=np.uint8), cv2.IMREAD_COLOR)
        if picture is None:          # damaged JPEG
            return
        turn = {90: cv2.ROTATE_90_COUNTERCLOCKWISE, 180: cv2.ROTATE_180,
                270: cv2.ROTATE_90_CLOCKWISE}.get(self._rotate_deg)
        if turn is not None:
            picture = cv2.rotate(picture, turn)
        image = Image()
        image.header = compressed.header
        image.height, image.width = picture.shape[:2]
        image.encoding = "bgr8"
        image.is_bigendian = 0
        image.step = image.width * 3
        image.data = picture.tobytes()
        self._image_pub.publish(image)

    # ------------------------------------------------------------ diagnostics

    def _publish_diagnostics(self):
        if self._robot_reachable and \
                time.monotonic() - self._last_rx_time > ROBOT_LOST_AFTER_S:
            self._robot_reachable = False
            self._last_seq = None
            self.get_logger().warn(
                "No data from the robot. Is it switched on and within range?")

        status = DiagnosticStatus()
        status.name = "marpy_dongle: radio link"
        status.hardware_id = (protocol.robot_id(self._robot_addr)
                              if self._robot_addr else "")
        if self._link is None:
            status.level, status.message = DiagnosticStatus.ERROR, "Dongle not connected"
        elif not self._robot_reachable:
            status.level, status.message = DiagnosticStatus.WARN, "No robot in range"
        else:
            status.level, status.message = DiagnosticStatus.OK, "Connected"

        total = self._rx_count + self._lost_count
        loss = 100.0 * self._lost_count / total if total else 0.0
        values = {
            "dongle_port": self._link.name if self._link else "",
            "robot_id": status.hardware_id,
            "packets_per_second": str(self._rx_count),
            "packet_loss_percent": f"{loss:.1f}",
            "rssi_at_dongle_dbm": str(self._last_rssi) if self._last_rssi else "unknown",
            "camera_frames_per_second": str(self._video_count),
            "camera_frames_dropped": str(self._video.dropped),
        }
        self._video_count = 0
        if self._robot_status is not None:
            rssi = self._robot_status.cmd_rssi
            values["rssi_at_robot_dbm"] = str(rssi) if rssi else "unknown"
            values["robot_firmware"] = self._robot_status.fw_version
            values["robot_imu_ok"] = str(self._robot_status.imu_ok)
            values["robot_uptime_s"] = str(self._robot_status.uptime_ms // 1000)
        status.values = [KeyValue(key=k, value=v) for k, v in values.items()]
        self._rx_count = 0
        self._lost_count = 0

        msg = DiagnosticArray()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.status = [status]
        self._diag_pub.publish(msg)


def main(args=None):
    rclpy.init(args=args)
    node = DongleBridge()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if node._link is not None:
            node._link.close()
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
