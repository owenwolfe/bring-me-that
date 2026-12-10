"""Track arm joints; add your arrow logic in draw_arm_direction()."""

import argparse
from pathlib import Path

import cv2
import mediapipe as mp

#to get angle of arrow
import math

from latest_frame_camera import LatestFrameCamera


CAMERA_INDEX = 0
POINTING_WINDOW_DEG = 35
POINTING_HOLD_MS = 300
SEARCH_HOLD_MS = 3000
MAX_POINTING_GAP_MS = 500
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
    
    


def main(publish_turn_speed=None, *, camera_index=CAMERA_INDEX, request_search=None):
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

    try:
        with (
            mp.tasks.vision.PoseLandmarker.create_from_options(pose_options) as pose,
            mp.tasks.vision.HandLandmarker.create_from_options(hand_options) as hands,
            LatestFrameCamera(camera_index) as camera,
        ):
            held_direction = 0
            held_since_ms = 0
            previous_frame_ms = None
            hold_ms = SEARCH_HOLD_MS if request_search else POINTING_HOLD_MS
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

                # restart the hold if the direction changes or frames stop
                if (
                    point_direction != held_direction
                    or previous_frame_ms is None
                    or timestamp_ms - previous_frame_ms > MAX_POINTING_GAP_MS
                ):
                    held_direction = point_direction
                    held_since_ms = timestamp_ms
                previous_frame_ms = timestamp_ms
                turn_speed = 0.0
                if held_direction and timestamp_ms - held_since_ms >= hold_ms:
                    if request_search:
                        # send one direction and exit after the jetson replies
                        request_search(held_direction)
                        break
                    turn_speed = held_direction * TURN_SPEED
                if request_search is None:
                    print(f"angular.z: {turn_speed:+.3f} rad/s")
                if publish_turn_speed is not None:
                    publish_turn_speed(turn_speed)
                cv2.imshow("Arm direction", frame)
                if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
                    break
    finally:
        cv2.destroyAllWindows()


def run_with_ros(topic=None, camera_index=CAMERA_INDEX):
    import rclpy
    from geometry_msgs.msg import Twist
    from rclpy.signals import SignalHandlerOptions

    rclpy.init(args=[], signal_handler_options=SignalHandlerOptions.NO)
    try:
        node = rclpy.create_node("pointing_turn")
        try:
            if topic is None:
                from std_srvs.srv import Trigger

                def request_search(direction):
                    # use the service for the direction already found by the pose loop
                    side = "left" if direction > 0 else "right"
                    client = node.create_client(Trigger, f"/search/{side}")
                    if not client.wait_for_service(timeout_sec=5.0):
                        raise RuntimeError("Start image_subscriber.py --search on the Jetson first.")
                    reply = client.call_async(Trigger.Request())
                    rclpy.spin_until_future_complete(node, reply, timeout_sec=5.0)
                    if not reply.done():
                        raise RuntimeError("The Jetson did not acknowledge the search.")
                    response = reply.result()
                    if not response.success:
                        raise RuntimeError(response.message)
                    print(response.message)

                main(camera_index=camera_index, request_search=request_search)
                return

            publisher = node.create_publisher(Twist, topic, 1)

            def publish_turn_speed(speed):
                message = Twist()
                message.angular.z = speed
                publisher.publish(message)

            try:
                main(publish_turn_speed, camera_index=camera_index)
            finally:
                publish_turn_speed(0.0)
        finally:
            node.destroy_node()
    except KeyboardInterrupt:
        pass
    finally:
        rclpy.try_shutdown()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Track pointing or trigger a one-shot YOLO search.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--ros-topic", help="Publish turn speed on this ROS 2 topic, for example /cmd_vel.")
    mode.add_argument("--search", action="store_true", help="Hold a three-second point to trigger the Jetson.")
    parser.add_argument("--camera-index", type=int, default=CAMERA_INDEX, help="Device index of the pointing camera.")
    args = parser.parse_args()
    if args.search or args.ros_topic:
        run_with_ros(args.ros_topic, args.camera_index)
    else:
        main(camera_index=args.camera_index)
