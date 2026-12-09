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


Running YOLO26 Tennis Ball Detection Model:
- Have a python 3.10.12 (virtual environment optional)
- Have Ultralytics python module installed
- Have Jetpack configured (if using Jetson)
- Have camera connected to device


## Notes

### Limitations
- Getting object close to camera may reduce detection confidence
