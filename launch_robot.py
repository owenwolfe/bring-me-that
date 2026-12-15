"""Supervise the Pi and Jetson processes for run_robot.sh."""

import argparse
from contextlib import ExitStack, contextmanager
import os
from pathlib import Path
import select
import shlex
import signal
import subprocess
import sys
import termios
from time import monotonic


ROOT = Path(__file__).resolve().parent
CAMERA_TOPIC = "/camera/image_compressed"
ARM_CONTROLLERS = {"joint_state_broadcaster", "arm_controller", "gripper_controller"}
STREAM_TIMEOUT = 10.0
PI_LEASE_TIMEOUT = 15.0


class Processes:
    def __init__(self, stack):
        self.stack = stack
        self.children = {}
        self.interrupted = False

    def start(self, name, command, *, stdin=subprocess.DEVNULL):
        if self.interrupted:
            raise KeyboardInterrupt
        print(f"Starting {name}", flush=True)
        child = subprocess.Popen(command, stdin=stdin, bufsize=0, start_new_session=True)
        self.children[name] = child
        self.stack.callback(self.stop, child)
        return child

    def check(self, *, allow_exit=None):
        if self.interrupted:
            raise KeyboardInterrupt
        for name, child in self.children.items():
            status = child.poll()
            if status is None:
                continue
            if child is allow_exit and status == 0:
                return False
            raise RuntimeError(f"{name} exited with status {status}")
        return True

    @staticmethod
    def stop(child):
        if child.stdin is not None:
            # EOF tells the Pi worker to stop in dependency order.
            try:
                child.stdin.close()
            except BrokenPipeError:
                pass
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                pass

        for sig, grace in ((signal.SIGINT, 5), (signal.SIGTERM, 2), (signal.SIGKILL, 1)):
            # A ROS launch command can leave descendants after its leader exits.
            try:
                os.killpg(child.pid, sig)
            except ProcessLookupError:
                child.wait()
                return
            try:
                child.wait(timeout=grace)
            except subprocess.TimeoutExpired:
                continue
            try:
                os.killpg(child.pid, 0)
            except ProcessLookupError:
                return


@contextmanager
def restore_terminal():
    terminal = sys.stdin.fileno()
    settings = termios.tcgetattr(terminal)
    try:
        yield
    finally:
        termios.tcsetattr(terminal, termios.TCSANOW, settings)


def run_pi(options, processes):
    if not options.vision_only:
        processes.start("arm hardware", [
            "ros2", "launch", "open_manipulator_x_bringup", "hardware.launch.py",
        ])
    processes.start("Pi camera", [sys.executable, "-u", str(ROOT / "Pi/image_publisher.py")])

    lease_deadline = monotonic() + PI_LEASE_TIMEOUT
    while processes.check():
        if select.select([sys.stdin], [], [], 0.2)[0]:
            if not os.read(sys.stdin.fileno(), 4096):
                return
            lease_deadline = monotonic() + PI_LEASE_TIMEOUT
        if monotonic() >= lease_deadline:
            raise RuntimeError("Lost the Jetson launcher heartbeat")


def start_pi(options, processes):
    worker = ["bash", "./run_robot.sh", "--pi-worker"]
    if options.vision_only:
        worker.append("--vision-only")
    ros_settings = [
        f"{key}={os.environ[key]}"
        for key in ("ROS_DOMAIN_ID", "RMW_IMPLEMENTATION", "ROS_LOCALHOST_ONLY")
    ]
    command = shlex.join(["env", *ros_settings, *worker])
    remote = f'cd "$HOME" && cd -- {shlex.quote(options.pi_repo)} && exec {command}'
    return processes.start("Pi session", [
        "ssh", "-T", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
        options.pi, remote,
    ], stdin=subprocess.PIPE)


def run_jetson(options, stack, processes):
    import rclpy
    from rclpy.qos import QoSProfile, ReliabilityPolicy
    from rclpy.signals import SignalHandlerOptions
    from sensor_msgs.msg import CompressedImage

    rclpy.init(args=[], signal_handler_options=SignalHandlerOptions.NO)
    stack.callback(rclpy.try_shutdown)
    node = rclpy.create_node("bring_me_that_launcher")
    stack.callback(node.destroy_node)
    if not options.vision_only:
        from controller_manager_msgs.srv import ListControllers
        from sensor_msgs.msg import JointState
        from std_srvs.srv import Trigger

        stack.enter_context(restore_terminal())

    camera_seen = None
    joints_seen = None

    def camera_received(message):
        nonlocal camera_seen
        if message.data:
            camera_seen = monotonic()

    def joints_received(message):
        nonlocal joints_seen
        if message.position:
            joints_seen = monotonic()

    qos = QoSProfile(depth=1, reliability=ReliabilityPolicy.BEST_EFFORT)
    node.create_subscription(CompressedImage, CAMERA_TOPIC, camera_received, qos)
    pi = start_pi(options, processes)
    next_heartbeat = monotonic()

    def tick():
        nonlocal next_heartbeat
        now = monotonic()
        if now >= next_heartbeat:
            try:
                pi.stdin.write(b"\n")
            except BrokenPipeError as exc:
                raise RuntimeError("Lost the Pi SSH session") from exc
            next_heartbeat = now + 1
        rclpy.spin_once(node, timeout_sec=0.2)
        if camera_seen is not None and monotonic() - camera_seen > STREAM_TIMEOUT:
            raise RuntimeError(f"No frames from {CAMERA_TOPIC} for {STREAM_TIMEOUT:g}s")

    def wait_for(description, ready):
        print(f"Waiting for {description}", flush=True)
        deadline = monotonic() + options.startup_timeout
        while processes.check():
            if ready():
                return
            if monotonic() >= deadline:
                raise RuntimeError(f"Timed out waiting for {description}")
            tick()

    wait_for(CAMERA_TOPIC, lambda: camera_seen is not None)
    preview_args = ["--headless"] if options.headless else []
    processes.start("MediaPipe pose and hands", [
        str(options.pose_python), "-u", str(ROOT / "body-pose-detection/arm-vector.py"),
        "--camera-topic", CAMERA_TOPIC, *preview_args,
    ])
    processes.start("YOLO", [
        str(options.yolo_python), "-u", str(ROOT / "Jetson/image_subscriber.py"),
        *preview_args,
    ])

    teleop = None
    if not options.vision_only:
        node.create_subscription(JointState, "/joint_states", joints_received, qos)
        controllers = node.create_client(ListControllers, "/controller_manager/list_controllers")
        pending = None
        next_request = 0.0
        active = set()

        def arm_ready():
            nonlocal pending, next_request, active
            now = monotonic()
            if pending is not None and pending.done():
                active = {item.name for item in pending.result().controller if item.state == "active"}
                pending = None
            if pending is None and now >= next_request and controllers.service_is_ready():
                pending = controllers.call_async(ListControllers.Request())
                next_request = now + 0.5
            return ARM_CONTROLLERS <= active and joints_seen is not None and now - joints_seen < 2

        wait_for("active arm controllers and live /joint_states", arm_ready)
        processes.start("MoveIt Servo", [
            "ros2", "launch", "open_manipulator_x_moveit_config", "servo.launch.py",
        ])
        start = node.create_client(Trigger, "/servo_node/start_servo")
        stop = node.create_client(Trigger, "/servo_node/stop_servo")
        wait_for("MoveIt Servo start and stop services",
                 lambda: start.service_is_ready() and stop.service_is_ready())
        wait_for("live /joint_states", lambda: monotonic() - joints_seen < 2)
        teleop = processes.start("keyboard teleoperation", [
            "ros2", "run", "open_manipulator_x_teleop", "open_manipulator_x_teleop",
        ], stdin=sys.stdin)

    print("Robot processes running. Press Ctrl-C to stop.", flush=True)
    while processes.check(allow_exit=teleop):
        tick()
        if teleop is not None and monotonic() - joints_seen > STREAM_TIMEOUT:
            raise RuntimeError(f"No /joint_states for {STREAM_TIMEOUT:g}s")


def main():
    parser = argparse.ArgumentParser(description="Run the bring-me-that stack from the Jetson.")
    parser.add_argument("--pi", help="SSH destination for the Raspberry Pi, such as ubuntu@robot-pi.")
    parser.add_argument("--pi-repo", default="bring-me-that", help="Pi checkout path relative to its home directory, or an absolute path.")
    parser.add_argument("--pose-python", type=Path, default=ROOT / "body-pose-detection/.venv.pointing/bin/python")
    parser.add_argument("--yolo-python", type=Path, default=ROOT / "Jetson/model/.venv/bin/python")
    parser.add_argument("--headless", action="store_true", help="Run vision without OpenCV windows.")
    parser.add_argument("--vision-only", action="store_true", help="Run the camera, MediaPipe, and YOLO only.")
    parser.add_argument("--startup-timeout", type=int, default=60, help="Seconds allowed for each readiness check.")
    parser.add_argument("--pi-worker", action="store_true", help=argparse.SUPPRESS)
    options = parser.parse_args()
    if not options.pi_worker:
        if not options.pi or options.pi.startswith("-"):
            parser.error("--pi must be a valid SSH destination")
        if options.startup_timeout <= 0:
            parser.error("--startup-timeout must be positive")
        if not options.vision_only and not sys.stdin.isatty():
            parser.error("keyboard teleoperation requires a terminal; use --vision-only for vision alone")
        # Keep the venv's bin/python path intact even when it is a symlink.
        options.pose_python = options.pose_python.expanduser().absolute()
        options.yolo_python = options.yolo_python.expanduser().absolute()
        for path in (options.pose_python, options.yolo_python):
            if not path.is_file() or not os.access(path, os.X_OK):
                parser.error(f"Python interpreter is missing or not executable: {path}")
        for path in (ROOT / "body-pose-detection/pose_landmarker_lite.task",
                     ROOT / "body-pose-detection/hand_landmarker.task", ROOT / "Jetson/model/train1.pt"):
            if not path.is_file():
                parser.error(f"Model file is missing: {path}")

    try:
        with ExitStack() as stack:
            processes = Processes(stack)

            def interrupt(_signum, _frame):
                # Let a child finish registering for cleanup before unwinding.
                processes.interrupted = True

            signal.signal(signal.SIGINT, interrupt)
            signal.signal(signal.SIGTERM, interrupt)
            if options.pi_worker:
                run_pi(options, processes)
            else:
                run_jetson(options, stack, processes)
    except KeyboardInterrupt:
        return 130
    except (OSError, RuntimeError) as exc:
        print(f"Startup or runtime error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
