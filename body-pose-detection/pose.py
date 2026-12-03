from pathlib import Path

import cv2
import mediapipe as mp

from latest_frame_camera import LatestFrameCamera

options = mp.tasks.vision.HandLandmarkerOptions(
    base_options=mp.tasks.BaseOptions(
        model_asset_path=str(Path(__file__).with_name("hand_landmarker.task"))
    ),
    running_mode=mp.tasks.vision.RunningMode.VIDEO,
    num_hands=2,
)
hands = mp.tasks.vision.HandLandmarker.create_from_options(options)

try:
    with LatestFrameCamera(1) as camera:
        for frame, timestamp_ms in camera:
            # OpenCV captures BGR frames. MediaPipe expects RGB.
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            result = hands.detect_for_video(image, timestamp_ms)

            height, width = frame.shape[:2]
            for hand in result.hand_landmarks:
                # Convert normalized landmark coordinates to pixels for drawing.
                points = [
                    (int(landmark.x * width), int(landmark.y * height))
                    for landmark in hand
                ]
                padding = 20
                x1 = max(0, min(x for x, y in points) - padding)
                y1 = max(0, min(y for x, y in points) - padding)
                x2 = min(width - 1, max(x for x, y in points) + padding)
                y2 = min(height - 1, max(y for x, y in points) + padding)
                cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
                cv2.putText(
                    frame, "hand", (x1, max(y1 - 8, 20)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2,
                )

                for landmark in hand:
                    x = int(landmark.x * width)
                    y = int(landmark.y * height)
                    cv2.circle(frame, (x, y), 4, (0, 255, 0), -1)

            cv2.imshow("Camera", frame)

            # press q or esc to quit.
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
finally:
    hands.close()
    cv2.destroyAllWindows()
