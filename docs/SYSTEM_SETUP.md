# System setup

Use this guide to reproduce the setup files and packages. This is only if you do not have the full project loaded or as a checkup to see if everything matches. For an already configured robot, go to the [startup guide](STARTUP_GUIDE.md).

## Captured baseline

| | Raspberry Pi 4 Model B Rev 1.4 | Jetson Orin Nano |
| --- | --- | --- |
| OS and architecture | Ubuntu 22.04.5 LTS, ARM64 | Ubuntu 22.04.5 LTS, ARM64 |
| Kernel | `5.15.0-1113-raspi` | `5.15.148-tegra` |
| Python and ROS | Python 3.10.12, ROS 2 Humble | Python 3.10.12, ROS 2 Humble |
| ROS environment | Fast DDS, domain `30`, network discovery | Fast DDS, domain `30`, network discovery |
| Captured ROS overlays | `~/colcon_ws/install` | `~/turtlebot3_ws/install` and `~/colcon_ws/install` |
| Application environment | `~/final-project/body-pose-detection/.env-pi4`, system site packages enabled | `~/final-project/model/.venv`, system site packages disabled |
| Vision packages | MediaPipe `0.10.18`, NumPy `1.26.4`, OpenCV Contrib `4.11.0.86` | PyTorch `2.8.0`, TorchVision `0.23.0`, Ultralytics `8.4.211`, NumPy `1.24.2`, OpenCV `4.10.0.84` |
| Selected APT packages | OpenCV `4.5.4+dfsg-9ubuntu4`, DYNAMIXEL SDK `4.1.0`, Create 3 messages `2.1.0` | Jetson Linux `36.4.4`, CUDA runtime `12.6.68`, cuDNN `9.3.0.75`, TensorRT `10.3.0.30` |

Both devices had ROS `cv_bridge` `3.2.1` in their APT inventories. The Jetson Linux release corresponds to JetPack 6.2.1. The CUDA and TensorRT rows describe system packages.

The Create 3 was changed from Iron firmware I.0.0 to Humble firmware H.2.6. ROS discovery and rotation and drive actions worked after the change. [Create 3 H.2.6 release notes](https://iroboteducation.github.io/create3_docs/releases/h_2_6/)

## Build ROS and the arm environment from the beginning

1. Put the Create 3, Pi, and Jetson on the same ROS-accessible network. Check the Create 3 web interface for firmware H.2.6, domain `30`, and the namespace. The working action names were `/rotate_angle` and `/drive_distance`. Use the [OpenMANIPULATOR-X Humble instructions](https://emanual.robotis.com/docs/en/platform/openmanipulator_x/quick_start_guide/) and the [Create 3 Humble setup](https://iroboteducation.github.io/create3_docs/setup/ubuntu2204/) for a fresh Ubuntu installation. The exact project APT sources and Netplan settings are pending capture.
2. Configure each ROS terminal with the shared environment below. For arm packages, also source `~/colcon_ws/install/setup.bash`. The Jetson had a TurtleBot3 overlay as well. Use the package checks in [troubleshooting](TROUBLESHOOTING.md) to confirm which overlay provides each package. 

   ```bash
   source /opt/ros/humble/setup.bash
   export ROS_DOMAIN_ID=30
   export RMW_IMPLEMENTATION=rmw_fastrtps_cpp
   export ROS_LOCALHOST_ONLY=0
   ```

3. On the Pi, the U2D2 was identified as `ttyUSB0` for serial devices. The measured latency timer was `1` ms after changing it from `16` ms to resolve DYNAMIXEL read failures. For a rebuild, place the following captured line in `/etc/udev/rules.d/99-dynamixel-latency.rules`. With arm bringup stopped, reload the rules and trigger an `add` event for the connected U2D2. Verify that the timer reads `1` before restarting arm bringup. Use the actual assigned serial device name if it changes.

   ```udev
   ACTION=="add", SUBSYSTEM=="usb-serial", DRIVER=="ftdi_sio", ATTR{latency_timer}="1"
   ```

   ```bash
   sudo udevadm control --reload-rules
   sudo udevadm trigger --action=add --subsystem-match=usb-serial --sysname-match=ttyUSB0 --settle
   cat /sys/bus/usb-serial/devices/ttyUSB0/latency_timer
   ```

## Project files and destinations

### Repository layout on either device

Use the repository folder as the parent directory.

```text
bring-me-that/
├── .gitignore
├── README.md
├── run_robot.sh
├── launch_robot.py
├── docs/
│   ├── STARTUP_GUIDE.md
│   ├── SYSTEM_SETUP.md
│   └── TROUBLESHOOTING.md
├── Pi/
│   └── image_publisher.py
├── body-pose-detection/
│   ├── README.md
│   ├── arm-vector.py
│   ├── latest_frame_camera.py
│   ├── pose.py
│   ├── requirements.txt
│   ├── pose_landmarker_lite.task
│   └── hand_landmarker.task                  # Add on the host running MediaPipe
└── Jetson/
    ├── image_subscriber.py
    ├── model/
    │   ├── run_model.py
    │   └── train1.pt
    └── ros_files_custom/
        ├── open_manipulator_x_teleop.cpp
        └── open_manipulator_x_teleop.hpp
```

- **Jetson.** Use the [ROS workspace placement below](#integrate-custom-arm-teleoperation-on-the-jetson) for the two custom teleoperation files.

### Integrate custom arm teleoperation on the Jetson

Changes the default fully open or fully closed gripper teleoperation commands to incremental commands. Each keypress requests a position change of `0.001`, bounded by the configured open and close limits. The commands below are for a rebuild and manually need to be built into ROS using colcon. [ROBOTIS Humble teleoperation package](https://github.com/ROBOTIS-GIT/open_manipulator/tree/humble/open_manipulator_x_teleop)

1. With the robot idle, source Humble and run `colcon list --base-paths src --packages-select open_manipulator_x_teleop` from `~/colcon_ws`. Use the reported package directory. Verify both destinations exist and save the original files outside the source tree before copying the pair.

   The workspace root on the Jetson is `/home/gpu995/colcon_ws/`. The `…/` below stands for any parent folders shown by `colcon list`. 
   ```text
   /home/gpu995/colcon_ws/
   ├── src/
   │   └── …/open_manipulator_x_teleop/
   │       ├── src/
   │       │   └── open_manipulator_x_teleop.cpp          # Copy from the project repo
   │       └── include/
   │           └── open_manipulator_x_teleop/
   │               └── open_manipulator_x_teleop.hpp     # Copy from the project repo
   └── install/
       ├── setup.bash                                   # Source after building
       └── open_manipulator_x_teleop/                    # Captured install prefix
   ```

2. Rebuild from the workspace root after copying both files into the source package. Start a fresh ROS terminal, source the overlay, and check which build ROS resolves.

   ```bash
   cd ~/colcon_ws
   colcon build --packages-select open_manipulator_x_teleop
   ```

   ```bash
   source /opt/ros/humble/setup.bash
   source ~/colcon_ws/install/setup.bash
   ros2 pkg prefix open_manipulator_x_teleop
   ```

3. Expect the prefix under `~/colcon_ws/install`. Use the [isolated gripper test](TROUBLESHOOTING.md#openmanipulator-x-and-gripper) to verify the deployed behavior. To restore the original behavior, restore both saved files and rebuild the same package.

## Python environments and models

### Pi pointing vector module

Build a virtual environment in the pointing directory if the working environment needs replacing. Run the setup in the directory that will contain the pointing scripts.

```bash
source /opt/ros/humble/setup.bash
/usr/bin/python3 -m venv --system-site-packages .env-pi4
source .env-pi4/bin/activate
export PYTHONNOUSERSITE=1
python -m pip install --only-binary=:all: \
  numpy==1.26.4 opencv-contrib-python==4.11.0.86 mediapipe==0.10.18
python -m pip check
```

### Jetson YOLO

Use the existing Jetson YOLO environment with the launcher flag `--yolo-python ~/final-project/model/.venv/bin/python`, or provide its interpreter at `Jetson/model/.venv/bin/python` in the checkout. Place the trained weights at `Jetson/model/train1.pt`.

### Jetson MediaPipe

Create the separate pointing environment in the Jetson checkout. The launcher uses its interpreter directly.

```bash
source /opt/ros/humble/setup.bash
cd ~/bring-me-that/body-pose-detection
/usr/bin/python3 -m venv --system-site-packages .venv.pointing
.venv.pointing/bin/python -m pip install -r requirements.txt
.venv.pointing/bin/python -m pip check
curl -fL -o hand_landmarker.task https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task
.venv.pointing/bin/python -c 'import cv2, cv_bridge, mediapipe, rclpy'
```
