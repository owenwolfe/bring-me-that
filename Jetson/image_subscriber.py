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
from functools import partial
from time import monotonic

import cv_bridge
import rclpy
from geometry_msgs.msg import Twist
from rclpy.node import Node
from sensor_msgs.msg import CompressedImage
from rclpy.qos import qos_profile_sensor_data
from rclpy.signals import SignalHandlerOptions
from std_srvs.srv import Trigger
import cv2

from ultralytics import YOLO

class Image_Subscriber(Node):
	def __init__(self, search=False, cmd_topic="/cmd_vel"):
		'''Initialize the ROS2 node and image interfaces'''
		super().__init__("image_subscriber")
		self.bridge = cv_bridge.CvBridge()
		qos = qos_profile_sensor_data
		if search:
			# keep the original camera topic with a one-frame queue for searching
			from rclpy.qos import QoSProfile, ReliabilityPolicy
			qos = QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT)
		self.subscription = self.create_subscription(CompressedImage, '/camera/image_compressed', self.image_callback, qos)

		self.model = None if search else YOLO("model/train1.pt")
		self.search = search
		self.direction = 0  # zero waits for a gesture, none ends the search
		self.turn_started = None
		if search:
			self.velocity = self.create_publisher(Twist, cmd_topic, 1)
			self.create_service(Trigger, '/search/left', partial(self.start_search, 1))
			self.create_service(Trigger, '/search/right', partial(self.start_search, -1))

	def start_search(self, direction, request, response):
		if self.direction == 0:
			# reply before loading yolo
			self.direction = direction
			self.last_frame_time = monotonic()
			response.success = True
			response.message = "Search accepted."
		else:
			response.message = "Only one search per launch."
		return response

	def publish_turn(self, speed):
		command = Twist()
		command.angular.z = speed
		self.velocity.publish(command)

	def timed_out(self):
		now = monotonic()
		return now - self.last_frame_time >= 2.0 or (
			self.turn_started is not None and now - self.turn_started >= 35.0
		)


	def image_callback(self, message):
		'''Save camera frame image'''
		if self.search:
			if not self.direction:
				return
			self.last_frame_time = monotonic()
			if self.model is None:
				self.model = YOLO("model/train1.pt")
				self.last_frame_time = monotonic()
				return  # wait for a fresh frame after loading yolo
		frame = self.bridge.compressed_imgmsg_to_cv2(message, desired_encoding="bgr8") # A numpy array retured

		# Make prediction of object detection
		results = self.model.predict(source=frame, device=0)

		#Display Target Area Box
		p1 = (160,120) # top left
		p4 = (480,360) # bottom right
		if not self.search:
			cv2.rectangle(frame, p1, p4, color=(0,255,0), thickness=2)


		# Section dervived from https://www.geeksforgeeks.org/computer_vision/object-detection-with-yolo-and-opencv/
		# Display boxes per detected object in each frame
		for result in results:
			class_names = result.names
			for box in result.boxes:
				if box.conf[0] > 0.4: # Only 40% or higher in confidence will be shown
					cls = int(box.cls[0])
					class_name = class_names[cls]
					# reuse the preview's detection check for the search
					if self.search:
						if class_name == "TENNIS BALL":
							self.direction = None
							self.get_logger().info("Tennis ball found.")
							return
						continue

					x1,y1,x2,y2 = map(int, box.xyxy[0])
					conf = float(box.conf[0])
					box_color = (255,0,0) # BGR
					cv2.rectangle(frame, (x1,y1), (x2,y2), box_color, 2)
					cv2.putText(frame, f"{class_name} {conf:.2f}", (x1, max(y1 - 10, 20)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, box_color, 2)

		if self.search:
			if self.turn_started is None:
				now = monotonic()
				if now - self.last_frame_time >= 2.0:
					self.last_frame_time = now
					return  # skip a stale first result while yolo warms up
				self.turn_started = now
			if not self.timed_out():
				self.publish_turn(self.direction * 0.2)
			return

		########## DEBUG #########
                # Display Video Frame
		cv2.imshow('Live Camera Feed', frame)
		cv2.waitKey(1)
		self.get_logger().info(f"received frame: {frame.shape}, detections: {len(results[0].boxes)}")
		#self.get_logger().info(f"received frame: {frame.shape}")


def main(args=None):
	parser = argparse.ArgumentParser()
	parser.add_argument("--search", action="store_true", help="Wait for one pointing-triggered search.")
	parser.add_argument("--cmd-topic", default="/cmd_vel", help="Velocity topic for search mode.")
	options, ros_args = parser.parse_known_args(args)
	rclpy.init(args=ros_args, signal_handler_options=SignalHandlerOptions.NO)
	node = Image_Subscriber(options.search, options.cmd_topic)
	try:
		if options.search:
			# poll so a missing camera frame still ends the search
			while rclpy.ok() and node.direction is not None:
				rclpy.spin_once(node, timeout_sec=0.1)
				if node.direction and node.timed_out():
					node.get_logger().info("Search or camera stream timed out.")
					break
		else:
			rclpy.spin(node)
	except KeyboardInterrupt:
		pass
	finally:
		if options.search and node.direction != 0 and rclpy.ok():
			node.publish_turn(0.0)
		node.destroy_node()
		rclpy.try_shutdown()
		if not options.search:
			cv2.destroyAllWindows()


if __name__ == "__main__":
	main()
