### Run it from the beginning

1. Set up each ROS terminal. Power on the Create 3 and put it, the Pi, and the Jetson on the same network. Run this before activating any Python environment:

source /opt/ros/humble/setup.bash
export ROS_DOMAIN_ID=30
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp
export ROS_LOCALHOST_ONLY=0

2. On the Pi, start the robot camera.

cd ~/bring-me-that
python3 Pi/image_publisher.py

Leave it running. From the Jetson, ros2 topic hz /camera/image_compressed should show frames arriving. If you also need the arm driver, its launch command is in the guide.

3. On the Jetson, start the search on a test topic.

source ~/final-project/model/.venv/bin/activate
cd ~/bring-me-that/Jetson
python3 image_subscriber.py --search --cmd-topic /search_test/cmd_vel

In a separate ROS terminal, run ros2 topic echo /search_test/cmd_vel.

4. On the computer with the pointing camera, start MediaPipe. Activate its MediaPipe environment and run from a graphical terminal or an X11-forwarded session:

cd ~/bring-me-that
python3 body-pose-detection/arm-vector.py --search --camera-index 0

Use the pointing camera’s actual index. If both cameras are on the Pi, its robot camera publisher already uses index 0.

Start with the tennis ball out of the robot camera’s view. Hold a point for three seconds in view of the pointing camera. The pointing preview closes after the Jetson accepts the request. On the test topic, look for angular.z at +0.2 or -0.2, then show the ball to the robot camera and verify it returns to 0.0.

5. Switch to the base after the test passes. Confirm the robot’s velocity topic with ros2 topic info /cmd_vel --verbose. With the base undocked and room to turn, restart the Jetson search with --cmd-topic /cmd_vel or the robot’s namespaced topic, then rerun the pointing command.

Each launch handles one search. Restart the Jetson search and pointing processes for another run. The Pi camera publisher can stay up. The control logic passed simulated checks, and the physical Create 3 run is still untested.
