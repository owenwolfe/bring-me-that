'''
	Name:
		Jonathan Ortiz Guzman
	Project:
		Robotics Final Project
	Description:
		A script that connects ROS2 with YOLO from Ultralytics. This
		was tested on a Jetson Orin Nano with a virtual Python 3.10.12
		environment. The model is a YOLO26 for object detection. 
		Followed and modified the official Ultralytics documentation
		for "YOLO with ROS Quickstart".
		Receives compressed images from the ROS topic to prevent 
		delay with large frame data but able to restore after receiving.


	Requirements:
		numpy 1.26.4
'''
import argparse
from pathlib import Path

import cv_bridge
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import CompressedImage
from rclpy.qos import QoSProfile, ReliabilityPolicy
import cv2

from ultralytics import YOLO

class Image_Subscriber(Node):
	def __init__(self, preview=True):
		'''Initialize the ROS2 node and image interfaces'''
		super().__init__("image_subscriber")
		self.bridge = cv_bridge.CvBridge()
		self.preview = preview
		self.model = YOLO(str(Path(__file__).resolve().parent / "model" / "train1.pt"))
		qos = QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT)
		self.subscription = self.create_subscription(CompressedImage, '/camera/image_compressed', self.image_callback, qos)


	def image_callback(self, message):
		'''Save camera frame image'''
		frame = self.bridge.compressed_imgmsg_to_cv2(message, desired_encoding="bgr8") # A numpy array retured

		# Make prediction of object detection
		results = self.model.predict(source=frame, device=0, verbose=False)
		self.get_logger().debug(f"received frame: {frame.shape}, detections: {len(results[0].boxes)}")
		if not self.preview:
			return

		#Display Target Area Box
		p1 = (160,120) # top left
		p4 = (480,360) # bottom right
		cv2.rectangle(frame, p1, p4, color=(0,255,0), thickness=2)


		# Section dervived from https://www.geeksforgeeks.org/computer_vision/object-detection-with-yolo-and-opencv/
		# Display boxes per detected object in each frame
		for result in results:
			class_names = result.names
			for box in result.boxes:
				if box.conf[0] > 0.4: # Only 40% or higher in confidence will be shown
					x1,y1,x2,y2 = map(int, box.xyxy[0])

					cls = int(box.cls[0])
					class_name = class_names[cls]
					conf = float(box.conf[0])
					box_color = (255,0,0) # BGR
					cv2.rectangle(frame, (x1,y1), (x2,y2), box_color, 2)
					cv2.putText(frame, f"{class_name} {conf:.2f}", (x1, max(y1 - 10, 20)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, box_color, 2)

		cv2.imshow('Live Camera Feed', frame)
		cv2.waitKey(1)


def main(args=None, *, preview=True):
	'''Start the ROS2 node'''
	rclpy.init(args = args)
	try:
		node = Image_Subscriber(preview=preview)
		try:
			rclpy.spin(node)
		finally:
			node.destroy_node()
	except (KeyboardInterrupt, ExternalShutdownException):
		pass
	finally:
		rclpy.try_shutdown()
		if preview:
			cv2.destroyAllWindows()

if __name__ == "__main__":
	parser = argparse.ArgumentParser(description="Run YOLO on the Pi camera stream.")
	parser.add_argument("--headless", action="store_true", help="Run without an OpenCV window.")
	options, ros_args = parser.parse_known_args()
	main(ros_args, preview=not options.headless)
