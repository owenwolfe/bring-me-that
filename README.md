# bring-me-that

## TO DO

1. **Move MediaPipe to the Jetson.** Review the existing pointing environment if it is still present. Validate pose and hand model initialization and ROS imports in a separate Python environment. Measure CPU usage and preview latency against the Pi, where MobaXterm showed about 90% CPU utilization during pointing. Start with CPU inference for MediaPipe and measure before changing delegates.
2. **Share the camera stream.** Give Jetson MediaPipe a subscriber to `/camera/image_compressed`. Keep YOLO and MediaPipe in separate ROS processes and Python environments. Confirm that the frames carry usable capture timestamps before associating results.
3. **Associate pointing with objects.** Compare a pointing ray and YOLO boxes in the same image coordinates. Match results by capture time and reject stale, low-confidence, or ambiguous candidates. A 2D ray alone cannot establish 3D object location.
4. **Verify movement before retrieval.** Preview the selected object and proposed rotation first. Designate one automatic `/cmd_vel` publisher and verify stopping on tracking loss, stale data, and process exit before enabling fused movement. Retain the Pi pointing demo and working Jetson YOLO pipeline as fallbacks.



## Description

### Project Operation Instructions
For the Pi with the Create3 robot and the Open Manipulator X arm actuator, run each command in separate terminals:
```bash
ros2 launch open_manipulator_x_bringup hardware.launch.py
python3 image_publisher.py
```

For the Jetson with the Ultralytics YOLO model and arm actuator teleoperation, run each command in separate terminals:
```bash
ros2 launch open_manipulator_x_moveit_config servo.launch.py
ros2 run open_manipulator_x_teleop open_manipulator_x_teleop
python3 image_subscriber.py
```

#### Create 3 keyboard teleoperation

On the Jetson, install the keyboard teleop package if it is missing.

```bash
sudo apt install ros-humble-teleop-twist-keyboard
```

In an interactive terminal, set the project's ROS environment and check that the Create 3 subscribes to `/cmd_vel` with type `geometry_msgs/msg/Twist`.

```bash
source /opt/ros/humble/setup.bash
export ROS_DOMAIN_ID=30
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp
export ROS_LOCALHOST_ONLY=0
ros2 topic info /cmd_vel --verbose
```

Undock the base, clear the area around it, and stop any other process sending velocity commands to the base before starting keyboard teleop.

```bash
ros2 run teleop_twist_keyboard teleop_twist_keyboard \
  --ros-args -p speed:=0.10 -p turn:=0.30
```

Press `i` to drive forward, `,` to reverse, `j` or `l` to turn in place, and `k` to stop. Press `Ctrl+C` to exit. If the Create 3 uses a namespace, check the full topic name with `ros2 topic list -t` and append a remap such as `-r cmd_vel:=/robot_1/cmd_vel` to the teleop command. [Create 3 keyboard teleop guide](https://iroboteducation.github.io/create3_docs/lessons/ros2/teleop-twist/) · [ROS keyboard teleop package](https://index.ros.org/p/teleop_twist_keyboard/)

### Project Packages And Environment Setup
Dynamixel OpenManipulatorX Setup Commands

- https://docs.robotis.com/docs/systems/openmanipulator_x/quick_start_guide/?ros=humble

- There is an error with the moveit debugging python package. To resolve, do the following:
  ```bash
  sudo dpkg --remove ros-humble-moveit-py-dbgsym
  sudo dpkg --remove ros-humble-moveit-py
  sudo apt --fix-broken install
  sudo dpkg --configure -a
  ```

iRobot Create 3 Setup Commands

- https://iroboteducation.github.io/create3_docs/setup/ubuntu2204/


### Set up and run YOLO26 on one Jetson

This setup was tested on `gpu004-desktop` with Ubuntu 22.04, Python 3.10, ROS 2 Humble, and Jetson Linux 36.4.4 (JetPack 6.2.1). The USB camera, ROS camera publisher, and YOLO subscriber all run on this Jetson. The commands assume the repository is checked out in `~/bring-me-that`. [JetPack 6.2.1 release notes](https://docs.nvidia.com/jetson/jetpack/6.2.1/release-notes/index.html)

#### 1. Install the system dependencies

Check the Jetson Linux release. The tested setup reports `R36` and revision `4.4`.

```bash
cat /etc/nv_tegra_release
```

Install the CUDA 12.6 runtime and the ROS camera dependencies.

```bash
sudo apt update &&
sudo apt install --no-remove \
  python3-venv python3-opencv ros-humble-cv-bridge ros-humble-rmw-fastrtps-cpp \
  cuda-libraries-12-6 libcufile-12-6 cuda-cupti-12-6 libcudnn9-cuda-12 &&
sudo ldconfig
```

#### 2. Create the YOLO environment and test CUDA

Run this setup once. Keep the YOLO environment at `~/.venvs/bring-me-that-yolo` so the existing project and pointing environments stay separate. [PyTorch wheels for JetPack 6.2](https://docs.pytorch.org/TensorRT/getting_started/jetpack.html)

```bash
source /opt/ros/humble/setup.bash
mkdir -p "$HOME/.venvs"
yolo_env="$HOME/.venvs/bring-me-that-yolo"

mkdir "$yolo_env" &&
/usr/bin/python3 -m venv --system-site-packages "$yolo_env" &&
"$yolo_env/bin/python" -m pip install \
  --index-url https://pypi.jetson-ai-lab.io/jp6/cu126 \
  torch==2.8.0 torchvision==0.23.0 &&
"$yolo_env/bin/python" -m pip install \
  numpy==1.26.4 opencv-python==4.10.0.84 ultralytics==8.4.211
```

The GPU test should print `CUDA test: 2.0`.

```bash
"$HOME/.venvs/bring-me-that-yolo/bin/python" -c \
  'import cv2, cv_bridge, rclpy, torch, torchvision, ultralytics; print("CUDA test:", (torch.ones(1, device="cuda") + 1).item())'
```

#### 3. Start the camera publisher and YOLO subscriber

Plug in the webcam. The publisher opens camera index `0`. Run the following ROS setup in both terminals.

```bash
source /opt/ros/humble/setup.bash
export ROS_DOMAIN_ID=30
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp
export ROS_LOCALHOST_ONLY=0
```

In the first terminal, publish camera frames to `/camera/image_compressed`.

```bash
cd "$HOME/bring-me-that"
/usr/bin/python3 Pi/image_publisher.py
```

In the second terminal, start YOLO from the `Jetson` directory so it can load `model/train1.pt`.

```bash
cd "$HOME/bring-me-that/Jetson"
"$HOME/.venvs/bring-me-that-yolo/bin/python" image_subscriber.py
```

Put a tennis ball in view and look for a detection in the preview or a positive detection count in the `received frame` logs. Use the Jetson desktop to evaluate preview responsiveness. SSH with X11 forwarding showed significant display lag even while detection worked. If the subscriber receives no frames, run `ros2 topic hz /camera/image_compressed` in a terminal with the same ROS settings.


## Notes

### Limitations
- Getting object close to camera may reduce detection confidence
