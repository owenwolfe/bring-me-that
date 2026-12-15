# Pointing control for the Create 3

The [full-stack launcher](../docs/STARTUP_GUIDE.md#start-the-full-stack-from-the-jetson) runs the pointing preview on the Jetson using the Pi's compressed camera stream. The steps below cover the local-camera pointing demo. For the Raspberry Pi 4, see the [Pi-specific setup](../docs/SYSTEM_SETUP.md#pi-pointing-vector-module) and [Pi pointing checklist](../docs/TROUBLESHOOTING.md#pi-mediapipe-pointing).

`arm-vector.py` uses the camera's wrist-to-index-fingertip arrow to command a slow turn in place. The ROS 2 publisher runs on the computer with the gesture camera and sends `geometry_msgs/msg/Twist` directly to the Create 3. YOLO can run alongside it with its existing camera pipeline. If that pipeline already owns the gesture camera, use a separate camera for pointing.

## 1. Set up the camera computer and robot

- Put the camera computer and Create 3 on the same network with ROS 2 discovery enabled. In the robot's web interface, check **Application → Configuration** for its ROS 2 domain ID and namespace. [Create 3 network and ROS 2 setup](https://iroboteducation.github.io/create3_docs/setup/ubuntu2204/) · [Domain IDs and namespaces](https://iroboteducation.github.io/create3_docs/setup/multi-robot/)
- Use the system Python for your ROS 2 installation. The commands below use Python 3.10 with ROS 2 Humble on Ubuntu 22.04. Run them from the repository root in Bash. The camera computer needs a graphical session for the OpenCV preview.

```bash
cd body-pose-detection
source /opt/ros/humble/setup.bash
/usr/bin/python3 -m venv --system-site-packages .venv.pointing
source .venv.pointing/bin/activate
python -m pip install -r requirements.txt
python -m pip check
curl -fL -o hand_landmarker.task https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task
python -c 'import numpy, cv2, mediapipe, rclpy; from geometry_msgs.msg import Twist; print("NumPy", numpy.__version__)'
```

The pointing environment pins NumPy 1.26.4. Its `opencv-contrib-python` package provides `cv2`. Use this environment for pointing and keep YOLO in its existing environment.

`pose_landmarker_lite.task` is included in the repository. If the wrong camera opens, set `CAMERA_INDEX` in `arm-vector.py` to the correct device index (usually `0` or `1`).

## 2. Confirm the robot's command topic

```bash
export ROS_DOMAIN_ID=0  # Use the value from the robot.
export ROS_LOCALHOST_ONLY=0
ros2 topic list -t
CMD_VEL=/cmd_vel       # Use the exact topic listed, e.g. /robot_1/cmd_vel.
ros2 topic info "$CMD_VEL" --verbose
```

Look for `geometry_msgs/msg/Twist` and the robot's motion-control subscriber before continuing. If it is missing, check the robot's network, domain ID, and namespace. Apply the same ROS setup and environment variables in each terminal. [Create 3 ROS 2 topics](https://iroboteducation.github.io/create3_docs/api/ros2/) · [Middleware configuration](https://iroboteducation.github.io/create3_docs/setup/xml-config/)

## 3. Preview and test the turn

1. Run `python arm-vector.py` for a camera-only preview. Hold the arrow within **35° of horizontal** on the image-left or image-right side for **300 ms**. Check the printed command for **+0.2 rad/s** on the left, **−0.2 rad/s** on the right, and **0.0** when you relax the gesture or tracking is lost. Press `q` or Esc to close the preview.
2. Undock the robot, give it room to turn, and stop any other publishers commanding its velocity. Start the same script with the topic discovered above.

   ```bash
   python arm-vector.py --ros-topic "$CMD_VEL"
   ```

3. Hold a left point, relax, then repeat on the right. Confirm that the robot turns in place and stops when you relax. To inspect the published commands from another ROS 2 terminal, run `ros2 topic echo /cmd_vel` with your actual topic name. Expect `linear.x` to stay at zero. Press `q` or Esc to exit.

[Create 3 velocity control](https://iroboteducation.github.io/create3_docs/api/moving-the-robot/#velocity-control)
