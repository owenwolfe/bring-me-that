# One-shot pointing search

The Pi publishes the robot camera feed. A second camera watches your pointing hand. After a three-second hold, `arm-vector.py` sends the direction to the Jetson and exits once the Jetson accepts it. The Jetson loads YOLO, checks the robot camera frames, and controls the Create 3 until the search ends.

## What changed in the code

### Pointing sends one direction

The original [pointing script](arm-vector.py) calculated a turn speed after a 300 ms hold and published it when running in direct-turn mode.

```python
if held_direction and timestamp_ms - held_since_ms >= POINTING_HOLD_MS:
    turn_speed = held_direction * TURN_SPEED

if publish_turn_speed is not None:
    publish_turn_speed(turn_speed)
```

In `--search` mode, the same gesture loop uses a three-second hold. Changing direction or losing the point resets the hold. Once it completes, the loop submits a search and exits after the Jetson accepts it.

```python
hold_ms = SEARCH_HOLD_MS if request_search else POINTING_HOLD_MS

# inside the existing camera loop
if held_direction and timestamp_ms - held_since_ms >= hold_ms:
    if request_search:
        # send one direction and exit after the jetson replies
        request_search(held_direction)
        break
    turn_speed = held_direction * TURN_SPEED
```

The existing pose code decides left or right. The service name carries that direction, and the ROS response acknowledges the request.

```python
side = "left" if direction > 0 else "right"
client = node.create_client(Trigger, f"/search/{side}")
```

### The Jetson loads YOLO after accepting the search

The original [Jetson subscriber](../Jetson/image_subscriber.py) loaded the model on startup.

```python
self.model = YOLO("model/train1.pt")
```

Search mode starts with the model unloaded. The existing YOLO preview still loads it on startup.

```python
self.model = None if search else YOLO("model/train1.pt")
```

The service remembers the direction and replies. The image callback loads YOLO after that and waits for a newer frame before making a prediction.

```python
if self.direction == 0:
    # reply before loading yolo
    self.direction = direction
    self.last_frame_time = monotonic()
    response.success = True
    response.message = "Search accepted."
```

### The existing YOLO box loop also checks for the target

The original loop already filtered boxes by confidence and read their class names for the preview. Search mode uses that same loop. A tennis ball above 0.4 confidence ends the search. At the end of a frame without a qualifying target, the Jetson sends the next slow turn command.

```python
if box.conf[0] > 0.4:
    cls = int(box.cls[0])
    class_name = class_names[cls]

    # reuse the preview's detection check for the search
    if self.search:
        if class_name == "TENNIS BALL":
            self.direction = None
            self.get_logger().info("Tennis ball found.")
            return
        continue

    # the existing preview drawing follows
```

```python
if not self.timed_out():
    self.publish_turn(self.direction * 0.2)
```

The publisher sets `Twist.angular.z`. The speed is `+0.2` rad/s for left and `-0.2` rad/s for right. If YOLO sees the ball on its first checked frame, the Jetson sends no nonzero velocity command.

### One cleanup path sends the stop command

The Jetson uses a short ROS wait so it can check the timeout even when the camera stops sending frames.

```python
while rclpy.ok() and node.direction is not None:
    rclpy.spin_once(node, timeout_sec=0.1)
    if node.direction and node.timed_out():
        node.get_logger().info("Search or camera stream timed out.")
        break
```

Finding the ball sets `direction` to `None`, which ends the loop. A two-second camera timeout or a 35-second turn limit also ends it. For an accepted search, the cleanup sends zero velocity before shutting down ROS.

```python
if options.search and node.direction != 0 and rclpy.ok():
    node.publish_turn(0.0)
```

## Run it from the beginning

### 1. Prepare both cameras and ROS

- Connect the **robot camera** to the Pi. The Pi camera publisher opens index `0` and sends frames on `/camera/image_compressed`.
- Connect the **pointing camera** to the computer running MediaPipe. Its index is local to that computer. If both cameras are plugged into the Pi, choose the pointing camera's index separately.
- Use the updated scripts on both machines. The Jetson needs `Jetson/model/train1.pt`. The pointing computer needs `pose_landmarker_lite.task` and `hand_landmarker.task` beside `arm-vector.py`.
- Use the preconfigured Python environments from the [system setup guide](../docs/SYSTEM_SETUP.md#python-environments-and-models). The camera commands below assume a repository checkout at `~/bring-me-that`.

Power on the Create 3 and put it, the Pi, and the Jetson on the same ROS-accessible network. Run this in **every new ROS terminal** before activating a virtual environment or sourcing the arm workspace. Use the robot's actual domain if it differs from the project's documented `30`.

```bash
source /opt/ros/humble/setup.bash
export ROS_DOMAIN_ID=30
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp
export ROS_LOCALHOST_ONLY=0
```

### 2. Pi terminal — start the robot camera

```bash
cd ~/bring-me-that
python3 Pi/image_publisher.py
```

Leave it running. From a separate Jetson ROS terminal, check that frames arrive. Press Ctrl+C when the check is done.

```bash
ros2 topic hz /camera/image_compressed
```

If the demo also needs the OpenMANIPULATOR-X arm driver, start it in a separate Pi terminal. The one-shot search controls the base. Arm movement is a separate operation.

```bash
source ~/colcon_ws/install/setup.bash
ros2 launch open_manipulator_x_bringup hardware.launch.py
```

### 3. Jetson terminal — start the search on a test topic

```bash
source ~/final-project/model/.venv/bin/activate
cd ~/bring-me-that/Jetson
python3 image_subscriber.py --search --cmd-topic /search_test/cmd_vel
```

The Jetson waits for the pointing request. In another ROS terminal, watch the test output before making the gesture.

```bash
ros2 topic echo /search_test/cmd_vel
```

### 4. Pointing terminal — start MediaPipe

Use the computer with the pointing camera. Activate its MediaPipe environment and run from a desktop terminal or an X11-forwarded session so the preview can open. On the Pi, the documented environment is `~/final-project/body-pose-detection/.env-pi4`. On the Jetson, use the separate MediaPipe environment installed there.

```bash
cd ~/bring-me-that
python3 body-pose-detection/arm-vector.py --search --camera-index 0
```

Replace `0` with the pointing camera's index. Begin with the tennis ball outside the **robot camera's** view. Stand where the **pointing camera** can see your right arm and index finger, then point left or right for three continuous seconds. The preview closes after the Jetson acknowledges the request. Once YOLO is ready, expect `angular.z` to become `+0.2` or `-0.2` on the test topic. Show the ball to the robot camera and verify that the command returns to `0.0`.

### 5. Run with the base connected

After the test topic behaves as expected, give the undocked base room to turn. Check the velocity topic for a Create 3 subscriber and the type `geometry_msgs/msg/Twist`.

```bash
ros2 topic info /cmd_vel --verbose
```

Restart the Jetson search with its YOLO environment still active. Use the actual namespaced topic if the robot uses one.

```bash
cd ~/bring-me-that/Jetson
python3 image_subscriber.py --search --cmd-topic /cmd_vel
```

Restart the pointing command and repeat the gesture. Each launch handles one search. To repeat it, restart the Jetson search and pointing processes while leaving the Pi camera publisher running.

The one-shot handoff, detection, turn direction, and stop behavior were checked with simulated inputs. The physical Create 3 run still needs verification.
