# bring-me-that

## TO DO

1. **Validate MediaPipe and YOLO on the Jetson.** Check both environments and model files, then measure CPU usage and preview latency with both running. The Pi publisher adds capture timestamps to the shared stream. Verify those timestamps on the robot before associating results.
2. **Associate pointing with objects.** Compare a pointing ray and YOLO boxes in the same image coordinates. Match results by capture time and reject stale, low-confidence, or ambiguous candidates. A 2D ray alone cannot establish 3D object location.
3. **Verify movement before retrieval.** Preview the selected object and proposed rotation first. Designate one automatic `/cmd_vel` publisher and verify stopping on tracking loss, stale data, and process exit before enabling fused movement. Retain the Pi pointing demo and working Jetson YOLO pipeline as fallbacks.



## Description

### Project Operation Instructions
From the Jetson, start the Pi camera and arm hardware, MediaPipe, YOLO, MoveIt Servo, and keyboard teleoperation with one command:

```bash
bash run_robot.sh --pi ubuntu@robot-pi
```

Use your Pi's SSH destination. The [startup guide](docs/STARTUP_GUIDE.md) covers environment paths, readiness checks, and shutdown.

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
