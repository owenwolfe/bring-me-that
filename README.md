# bring-me-that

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
