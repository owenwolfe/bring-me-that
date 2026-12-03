"""Track arm joints; add your arrow logic in draw_arm_direction()."""

from pathlib import Path

import cv2
import mediapipe as mp

from latest_frame_camera import LatestFrameCamera


CAMERA_INDEX = 1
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
    
    


def main():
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
            LatestFrameCamera(CAMERA_INDEX) as camera,
        ):
            for frame, timestamp_ms in camera:
                #resize frame bc its too small
                frame = cv2.resize(frame, None, fx=2.25, fy=2.25, interpolation=cv2.INTER_AREA)
                # Track the latest RGB frame using its capture timestamp.
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                result = pose.detect_for_video(image, timestamp_ms)
                # Start hand tracking here using the same image and timestamp.
                hand_result = hands.detect_for_video(image, timestamp_ms)
                index_tip = None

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

                        # Add your vector logic in this function.
                        draw_arm_direction(frame, shoulder, elbow, wrist, side)

                cv2.imshow("Arm direction", frame)
                if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
                    break
    finally:
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
