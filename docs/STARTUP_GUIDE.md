# Startup guide

Use this file for first time setup. Each command should live in its own terminal unless it outputs once instead of process. See [SYSTEM_SETUP.md for file placement](SYSTEM_SETUP.md#project-files-and-destinations)

## 1. Create 3

Power on the base and wait for it to join the robot network. Confirm H.2.6 firmware and domain `30` in the web interface. Leave movement commands idle during bringup. If assigning to another network, follow these instructions: https://iroboteducation.github.io/create3_docs/setup/provision/

## 2. Raspberry Pi

Log in to the Pi. Run the following in each ROS terminal on either device, before sourcing any workspace overlay or activating a Python environment.

```bash
source /opt/ros/humble/setup.bash
export ROS_DOMAIN_ID=30
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp
export ROS_LOCALHOST_ONLY=0
```

Check `ros2 node list` and `ros2 action list -t`. The Create 3 should be discoverable, with `/rotate_angle` and `/drive_distance` available. If discovery fails, use the [ROS checklist](TROUBLESHOOTING.md#ros-discovery).

Connect the streaming camera to the Pi. In a separate ROS terminal, run the deployed `image_publisher.py` by its actual path. From a repository checkout on the Pi, the command is:

```bash
cd ~/bring-me-that
python3 Pi/image_publisher.py
```

From another ROS terminal, run `ros2 topic list -t` and `ros2 topic hz /camera/image_compressed`. Expect `sensor_msgs/msg/CompressedImage` and a sustained stream. The measured baseline was approximately 15 FPS. Both the stream publisher and Pi pointing use camera index `0`. The [Pi pointing checklist](TROUBLESHOOTING.md#pi-mediapipe-pointing) covers running it in isolation.

## 3. OpenMANIPULATOR-X arm

Power the arm via a switch on the side of the U2D2, ensure battery is connected, and position arm as shown here: https://docs.robotis.com/docs/systems/openmanipulator_x/quick_start_guide/basic_operation. In a dedicated Pi ROS terminal, source the arm overlay and launch the hardware driver.

```bash
source ~/colcon_ws/install/setup.bash
ros2 launch open_manipulator_x_bringup hardware.launch.py
```

In a second Pi ROS terminal, run `ros2 control list_controllers` and `ros2 topic echo /joint_states --once`. Expect `joint_state_broadcaster`, `arm_controller`, and `gripper_controller` to be active. Check `ros2 action list -t` for `/arm_controller/follow_joint_trajectory` and `/gripper_controller/gripper_cmd`.

## 4. Jetson

Use a Jetson graphical session for the OpenCV YOLO preview. The subscriber calls `cv2.imshow()`. Verify `echo "$DISPLAY"` from the shell that will start it. After applying the shared ROS environment, use separate terminals for the following commands.

**YOLO subscriber**

```bash
source ~/final-project/model/.venv/bin/activate
cd ~/final-project/model/Jetson
python3 image_subscriber.py
```

Expect a live image with detections when a recognizable object enters the frame. For a repository checkout, use `cd ~/bring-me-that/Jetson` so the subscriber still resolves `model/train1.pt`.

**MoveIt Servo**

```bash
source ~/colcon_ws/install/setup.bash
ros2 launch open_manipulator_x_moveit_config servo.launch.py
```

**Keyboard teleoperation**

```bash
source ~/colcon_ws/install/setup.bash
ros2 run open_manipulator_x_teleop open_manipulator_x_teleop
```

In the teleoperation terminal, use the printed key map. For an isolated check of the custom incremental gripper behavior, see [arm and gripper troubleshooting](TROUBLESHOOTING.md#openmanipulator-x-and-gripper).

## Shutdown

Stop any active motion test and confirm the base and arm are stationary. Close keyboard teleoperation, stop MoveIt Servo and the YOLO subscriber, then stop the Pi camera publisher and arm bringup. Power down hardware as needed once the processes are stopped. The normal pointing exit path attempts to send one zero-velocity message. Physical stopping after tracking loss, process interruption, or communication loss still needs verification.


## IN CASE ARM COLLIDES WITH ITSELF (RED LED LIGHTS ON SERVO MOTORS)

**Power off arm immediately via switch next to U2D2 board!!!**