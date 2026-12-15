"""Track arm joints; add your arrow logic in draw_arm_direction()."""

import argparse
from contextlib import contextmanager
from pathlib import Path
from time import time_ns

import cv2
import mediapipe as mp

#to get angle of arrow
import math

from latest_frame_camera import LatestFrameCamera


CAMERA_INDEX = 0
POINTING_WINDOW_DEG = 35
POINTING_HOLD_MS = 300
TURN_SPEED = 0.2  # rad/s
MODEL_DIR = Path(__file__).resolve().parent
POSE_MODEL_PATH = MODEL_DIR / "pose_landmarker_lite.task"
HAND_MODEL_PATH = MODEL_DIR / "hand_landmarker.task"
# Shoulder, elbow, wrist indices (the person's left/right).
ARM_JOINTS = {"right arm": (12, 14, 16)}

# Hands: really just need the pointer finger
HAND_JOINTS = {"right hand": (8)}


def draw_arm_direction(frame, shoulder, elbow, wrist, side):
    """Points are pixel (x, y): x goes right, y goes down."""
    # TODO: Choose shoulder -> wrist or elbow -> wrist for your vector.
    # TODO: Draw the vector with cv2.arrowedLine(frame, start, end, color, 2).
    # TODO: Map the vector to robot rotation after camera calibration.
    
    


@contextmanager
def stream_camera(topic):
    """Yield the latest compressed ROS frame with its capture timestamp."""
    import rclpy
    from cv_bridge import CvBridge
    from rclpy.executors import ExternalShutdownException
    from rclpy.qos import QoSProfile, ReliabilityPolicy
    from sensor_msgs.msg import CompressedImage

    rclpy.init(args=[])
    node = rclpy.create_node("pointing_preview")
    pending = None

    def receive(message):
        nonlocal pending
        pending = message

    def frames():
        nonlocal pending
        previous_ms = -1
        try:
            while rclpy.ok():
                rclpy.spin_once(node, timeout_sec=0.1)
                if pending is None:
                    continue
                message, pending = pending, None
                stamp = message.header.stamp
                capture_ms = stamp.sec * 1000 + stamp.nanosec // 1_000_000
                # MediaPipe VIDEO mode requires strictly increasing timestamps.
                previous_ms = max(capture_ms or time_ns() // 1_000_000, previous_ms + 1)
                frame = bridge.compressed_imgmsg_to_cv2(message, desired_encoding="bgr8")
                yield frame, previous_ms
        except ExternalShutdownException:
            return

    try:
        bridge = CvBridge()
        qos = QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT)
        node.create_subscription(CompressedImage, topic, receive, qos)
        yield frames()
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


def main(publish_turn_speed=None, *, camera_topic=None, preview=True):
    for model_path in (POSE_MODEL_PATH, HAND_MODEL_PATH):
        if not model_path.is_file():
            raise FileNotFoundError(f"Download the model to {model_path}")

    pose_options = mp.tasks.vision.PoseLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(POSE_MODEL_PATH)),
        running_mode=mp.tasks.vision.RunningMode.VIDEO,
        num_poses=1,
    )
    hand_options = mp.tasks.vision.HandLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(HAND_MODEL_PATH)),
        running_mode=mp.tasks.vision.RunningMode.VIDEO,
        num_hands=1,
    )

    source = stream_camera(camera_topic) if camera_topic else LatestFrameCamera(CAMERA_INDEX)
    try:
        with (
            mp.tasks.vision.PoseLandmarker.create_from_options(pose_options) as pose,
            mp.tasks.vision.HandLandmarker.create_from_options(hand_options) as hands,
            source as camera,
        ):
            held_direction = 0
            held_since_ms = 0
            for frame, timestamp_ms in camera:
                #resize frame bc its too small
                frame = cv2.resize(frame, None, fx=1, fy=1, interpolation=cv2.INTER_AREA)
                # Track the latest RGB frame using its capture timestamp.
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                result = pose.detect_for_video(image, timestamp_ms)
                # Start hand tracking here using the same image and timestamp.
                hand_result = hands.detect_for_video(image, timestamp_ms)
                index_tip = None

                point_direction = 0

                if hand_result.hand_landmarks:
                    index_tip = hand_result.hand_landmarks[0][8]

                height, width = frame.shape[:2]
                for landmarks in result.pose_landmarks:
                    for side, indices in ARM_JOINTS.items():
                        joints = [landmarks[index] for index in indices]
                        # Skip this arm if any of its three joints has low visibility.
                        if any(
                            joint.visibility is None or joint.visibility < 0.5
                            for joint in joints
                        ):
                            continue

                        # Convert normalized coordinates to screen pixels for drawing.
                        shoulder, elbow, wrist = [
                            (int(joint.x * width), int(joint.y * height))
                            for joint in joints
                        ]

                        for point in (shoulder, elbow, wrist):
                            cv2.circle(frame, point, 5, (0, 255, 0), -1)

                        #draw line from shoulder to elbow, then arrow from elbow to wrist,
                        # and then wrist to pointer finger
                        cv2.line(frame, shoulder, elbow, (0, 0, 255), thickness=3)
                        cv2.line(frame, elbow, wrist, (0, 0, 255), thickness=3)

                        if index_tip is not None:
                            tip_xy = (int(index_tip.x * width), int(index_tip.y * height))
                            cv2.arrowedLine(frame, wrist, tip_xy, (255, 0, 0), thickness=5)

                            dx = tip_xy[0] - wrist[0]
                            dy = tip_xy[1] - wrist[1]
                            if math.hypot(dx, dy) >= 8:
                                angle_deg = abs(math.degrees(math.atan2(dy, dx)))
                                if angle_deg <= POINTING_WINDOW_DEG:
                                    point_direction = -1  # image right
                                elif angle_deg >= 180 - POINTING_WINDOW_DEG:
                                    point_direction = 1  # image left

                        # Add vector logic in this function.
                        draw_arm_direction(frame, shoulder, elbow, wrist, side)

                if point_direction != held_direction:
                    held_direction = point_direction
                    held_since_ms = timestamp_ms
                turn_speed = 0.0
                if held_direction and timestamp_ms - held_since_ms >= POINTING_HOLD_MS:
                    turn_speed = held_direction * TURN_SPEED
                if camera_topic is None:
                    print(f"angular.z: {turn_speed:+.3f} rad/s")
                if publish_turn_speed is not None:
                    publish_turn_speed(turn_speed)
                if preview:
                    cv2.imshow("Arm direction", frame)
                    if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
                        break
    finally:
        if preview:
            cv2.destroyAllWindows()


def run_with_ros(topic):
    import rclpy
    from geometry_msgs.msg import Twist
    from rclpy.signals import SignalHandlerOptions

    rclpy.init(args=[], signal_handler_options=SignalHandlerOptions.NO)
    try:
        node = rclpy.create_node("pointing_turn")
        try:
            publisher = node.create_publisher(Twist, topic, 1)

            def publish_turn_speed(speed):
                message = Twist()
                message.angular.z = speed
                publisher.publish(message)

            try:
                main(publish_turn_speed)
            except KeyboardInterrupt:
                pass
            finally:
                publish_turn_speed(0.0)
        finally:
            node.destroy_node()
    finally:
        rclpy.try_shutdown()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Track pointing and optionally publish ROS 2 Twist commands.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--ros-topic", help="Publish local-camera turn speed on this ROS 2 topic.")
    mode.add_argument("--camera-topic", help="Preview pointing from a ROS 2 compressed camera stream.")
    parser.add_argument("--headless", action="store_true", help="Run without an OpenCV window.")
    args = parser.parse_args()
    if args.ros_topic:
        if args.headless:
            parser.error("--ros-topic requires the pointing preview window")
        run_with_ros(args.ros_topic)
    else:
        try:
            main(camera_topic=args.camera_topic, preview=not args.headless)
        except KeyboardInterrupt:
            pass
