'''
        Name:
                Jonathan Ortiz Guzman
        Project:
                Robotics Final Project
        Description:
                A script that connects ROS2 with YOLO from Ultralytics. This
                file is intended for an Ubuntu 22.04 with ROS2 and Python 3.10.12
                environment. The model is a YOLO26 for object detection.
                Followed and modified the official Ultralytics documentation
                for "YOLO with ROS Quickstart". Images are compressed for
                reduced frame latency.

'''
import cv_bridge
import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import CompressedImage
import cv2

class Image_Publisher(Node):
	'''Passes camera frames to Jetson for processing'''
	def __init__(self):
		'''Initialize the ROS2 node, and opencv camera processing'''
		super().__init__("image_publisher")


		qos = QoSProfile(depth=10, reliability=ReliabilityPolicy.RELIABLE)
		self.publisher = self.create_publisher(CompressedImage, "/camera/image_compressed", qos)
		self.bridge = cv_bridge.CvBridge()

		# OpenCV implementation for camera loading
		self.camera = cv2.VideoCapture(0)
		if not self.camera.isOpened():
			self.camera.release()
			raise RuntimeError("Could not open camera 0")
		self.timer = self.create_timer(0.01, self.publish_frame) # 1 second for 10 frames

	def publish_frame(self):
		ret, frame = self.camera.read()

		if not ret:
			self.get_logger().warning("Failed to get camera frame")
			return

		stamp = self.get_clock().now().to_msg()
		message = self.bridge.cv2_to_compressed_imgmsg(frame, dst_format="jpg")
		message.header.stamp = stamp
		self.publisher.publish(message)


def main(args=None):
	rclpy.init(args=args)
	try:
		node = Image_Publisher()
		try:
			rclpy.spin(node)
		finally:
			node.camera.release()
			node.destroy_node()
	except (KeyboardInterrupt, ExternalShutdownException):
		pass
	finally:
		rclpy.try_shutdown()

if __name__ == "__main__":
	main()
