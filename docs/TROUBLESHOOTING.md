# Troubleshooting and component isolation

Apply the [shared ROS environment](SYSTEM_SETUP.md#rebuild-ros-and-the-arm-environment) in each diagnostic terminal. Check the affected subsystem before restarting other components.

## ROS discovery

1. In both shells, run `printenv ROS_DISTRO ROS_DOMAIN_ID RMW_IMPLEMENTATION ROS_LOCALHOST_ONLY`. Expect `humble`, `30`, `rmw_fastrtps_cpp`, and `0`, in that order. Confirm that the Create 3 is on the same network with the expected domain and namespace.
2. Run `ros2 node list`, `ros2 topic list -t`, and `ros2 action list -t`. On a terminal missing the arm packages, source the arm overlay and use `ros2 pkg prefix open_manipulator_x_bringup` to check where ROS resolves the package.
3. If discovery appears stale after fixing the terminal environment, refresh the CLI daemon and check direct discovery.

   ```bash
   ros2 daemon stop
   ros2 daemon start
   ros2 node list --no-daemon --spin-time 10
   ```

## Create 3

Check for H.2.6 in the web interface if the base is absent or motion actions are unavailable. The working setup became discoverable after changing from Iron I.0.0 to Humble H.2.6. On the Pi, `ros2 interface show irobot_create_msgs/action/RotateAngle` confirms the local message package is visible. Check `ros2 action list -t` for the endpoints before sending a goal.

In an open area, with the base undocked and other motion inputs idle, run one verified test at a time. Positive rotation is counterclockwise. The examples turn about 15 degrees in each direction and drive forward 10 cm.

```bash
ros2 action send_goal /rotate_angle irobot_create_msgs/action/RotateAngle \
  '{angle: 0.2618, max_rotation_speed: 0.2}' --feedback
ros2 action send_goal /rotate_angle irobot_create_msgs/action/RotateAngle \
  '{angle: -0.2618, max_rotation_speed: 0.2}' --feedback
ros2 action send_goal /drive_distance irobot_create_msgs/action/DriveDistance \
  '{distance: 0.1, max_translation_speed: 0.05}' --feedback
```

[Create 3 movement interface](https://iroboteducation.github.io/create3_docs/api/moving-the-robot/)

## OpenMANIPULATOR-X and gripper

- For `FastSyncRead Rx Fail`, `-3001`, `Dynamixel Read Fail`, or `SYNC_READ_FAIL`, check the U2D2 connection and serial device name, then read `/sys/bus/usb-serial/devices/ttyUSB0/latency_timer`. A temporary test is `echo 1 | sudo tee /sys/bus/usb-serial/devices/ttyUSB0/latency_timer`. For persistence use the [captured udev rule](SYSTEM_SETUP.md#rebuild-ros-and-the-arm-environment).
- Run `ros2 control list_controllers`, `ros2 action list -t`, and `ros2 topic echo /joint_states --once`. Look for active arm and gripper controllers, their action servers, and live joint states. If Servo or teleoperation cannot find the arm, check these interfaces from the Jetson as well as the Pi.
- With the base stationary, run [the Jetson Servo and keyboard teleoperation commands](STARTUP_GUIDE.md#4-jetson). Confirm the package prefix comes from the intended workspace, then press `o` and `p` individually and inspect `gripper_left_joint` in `/joint_states`. The custom code requests a `0.001` position step per press. The measured open position was about `0.01898`, closed about `-0.0099`, and a foam ball was grasped around `0.007` with `max_effort: 0.2`. These are observations for this arm.
- If APT configuration fails on the MoveIt Python or debug-symbol packages during a rebuild, capture the exact error and inspect `dpkg --audit` and `apt-cache policy ros-humble-moveit-py ros-humble-moveit-py-dbgsym`. The earlier project notes recorded removal of the two packages followed by `sudo apt --fix-broken install` and `sudo dpkg --configure -a`. Confirm the failure matches and inspect APT's proposed changes before applying that recovery.

## Pi camera stream

1. Run `ls -l /dev/video*` and, if installed, `v4l2-ctl --list-devices` to map the connected camera. The captured device list did not establish a stable index-to-camera mapping. Both Pi scripts currently ask for index `0`.
2. If the publisher reports a frame read failure, check camera permissions and whether another local process owns that device. If installed, `fuser -v /dev/video0` identifies users of that device node. Stop the Pi pointing preview when isolating the stream.
3. Run `ros2 topic info /camera/image_compressed --verbose` and `ros2 topic hz /camera/image_compressed`. Expect a compressed image publisher and a rate near the observed 15 FPS when conditions are comparable. Repeat from the Jetson to distinguish camera acquisition from network discovery or delivery.

## Jetson YOLO

1. Activate `~/final-project/model/.venv` after sourcing ROS. Check which interpreter and libraries the process loads.

   ```bash
   python -c 'import sys, cv2, numpy, torch, rclpy, cv_bridge; print(sys.executable); print(cv2.__version__, numpy.__version__, torch.__version__); print(torch.version.cuda, torch.cuda.is_available())'
   python -m pip check
   ```

2. From the subscriber's `Jetson` directory, verify `model/train1.pt` exists. Use a local test image to isolate inference from ROS by running `yolo predict model=model/train1.pt source=/path/to/test-image.jpg device=0` with a real image path.
3. If local inference works but the subscriber receives no frames, check [the Pi camera stream](#pi-camera-stream) from both devices. If frames arrive but the GUI fails with an xcb or display error, check `echo "$DISPLAY"` and start the subscriber from a Jetson graphical session.
4. For NumPy ABI or `cv2` import failures, compare the environment against the [captured baseline](SYSTEM_SETUP.md#captured-baseline). Previous MediaPipe installation in the YOLO environment upgraded NumPy to 2.x and introduced multiple OpenCV distributions sharing the `cv2` namespace.

## Pi MediaPipe pointing

1. Close the Pi streaming publisher if it uses the same camera. Use a graphical session on the Pi or an SSH session with X11 forwarding. MobaXterm with X11 forwarding worked during testing. For xcb failures, check `echo "$DISPLAY"`, `command -v xauth`, and `sudo sshd -T | rg x11` or `sudo sshd -T | grep x11`.
2. Open the preview from the deployed environment. Expect live landmarks, the pointing arrow, and printed `angular.z` values of about `+0.200`, `-0.200`, or `+0.000` rad/s. Press `q` or Esc to exit.

   ```bash
   cd ~/final-project/body-pose-detection
   source /opt/ros/humble/setup.bash
   source .env-pi4/bin/activate
   export PYTHONNOUSERSITE=1
   python arm-vector.py
   ```

3. If the prompt shows an activated environment but the packages are wrong, check `python -c 'import sys, mediapipe; print(sys.executable); print(mediapipe.__version__, mediapipe.__file__)'`. A copied environment pointed back to the Jetson and fell through to system Python. Rebuild it locally using the [Pi setup pins](SYSTEM_SETUP.md#pi-pointing). An AES-related illegal instruction at model initialization was reproduced with MediaPipe `1.3.0` and resolved with `0.10.18`. The `prctl(PR_SVE_GET_VL) failed` and TensorFlow Lite feedback manager messages were observed during successful inference.
4. For a supervised motion test, apply the shared ROS environment, confirm the base subscriber and `geometry_msgs/msg/Twist` using `ros2 topic info /cmd_vel --verbose`, and stop other active motion publishers. Run `python arm-vector.py --ros-topic /cmd_vel`. Observe left and right turns, release the gesture, and confirm the base stops. Inspect commands from a second ROS terminal with `ros2 topic echo /cmd_vel`.
5. To profile the Pi, use `top` and press `1` for per-core usage, or run `ps -eo pid,comm,%cpu,%mem --sort=-%cpu | head -15`. Record the display mode and other running processes with the measurement. The earlier approximately 90% observation included an X11 preview.
