"""Track arm joints; add your arrow logic in draw_arm_direction()."""

import time
from pathlib import Path

import cv2
import mediapipe as mp


CAMERA_INDEX = 1
MODEL_PATH = Path(__file__).with_name("pose_landmarker_lite.task")
# Shoulder, elbow, wrist indices (the person's left/right).
ARM_JOINTS = {"left": (11, 13, 15), "right": (12, 14, 16)}


def draw_arm_direction(frame, shoulder, elbow, wrist, side):
    """Points are pixel (x, y): x goes right, y goes down."""
    # TODO: Choose shoulder -> wrist or elbow -> wrist for your vector.
    # TODO: Draw the vector with cv2.arrowedLine(frame, start, end, color, 2).
    # TODO: Map the vector to robot rotation after camera calibration.
    pass


def main():
    if not MODEL_PATH.is_file():
        raise FileNotFoundError(f"Download the Pose model to {MODEL_PATH}")

    options = mp.tasks.vision.PoseLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(MODEL_PATH)),
        running_mode=mp.tasks.vision.RunningMode.VIDEO,
        num_poses=1,
    )

    with mp.tasks.vision.PoseLandmarker.create_from_options(options) as pose:
        camera = cv2.VideoCapture(CAMERA_INDEX)
        try:
            if not camera.isOpened():
                raise RuntimeError(f"Could not open camera {CAMERA_INDEX}")

            while True:
                ok, frame = camera.read()
                if not ok:
                    break

                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                timestamp_ms = time.monotonic_ns() // 1_000_000
                result = pose.detect_for_video(image, timestamp_ms)

                height, width = frame.shape[:2]
                for landmarks in result.pose_landmarks:
                    for side, indices in ARM_JOINTS.items():
                        joints = [landmarks[index] for index in indices]
                        if any(
                            joint.visibility is None or joint.visibility < 0.5
                            for joint in joints
                        ):
                            continue

                        shoulder, elbow, wrist = [
                            (int(joint.x * width), int(joint.y * height))
                            for joint in joints
                        ]
                        for point in (shoulder, elbow, wrist):
                            cv2.circle(frame, point, 5, (0, 255, 0), -1)

                        draw_arm_direction(frame, shoulder, elbow, wrist, side)

                cv2.imshow("Arm direction", frame)
                if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
                    break
        finally:
            camera.release()
            cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
