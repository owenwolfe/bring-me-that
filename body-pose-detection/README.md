# Hand tracking

Requires Python and a camera; run these commands from `body-pose-detection`.

```bash
python3 -m venv .env
source .env/bin/activate
pip install mediapipe opencv-python
curl -L -o hand_landmarker.task https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task
python pose.py
```

Honestly not sure about the criteria for whether its `1` or `0` but you can just
switch it back and forth until it reads your correct camera. Once video input is on screen,
you can press `q` or `esc` to exit.
