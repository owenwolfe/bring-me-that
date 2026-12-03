from threading import Condition, Event, Thread
from time import monotonic_ns

import cv2


class LatestFrameCamera:
    """Read the webcam continuously, keeping one pending frame for tracking."""

    def __init__(self, camera_index):
        self._camera_index = camera_index
        self._condition = Condition()
        self._stop = Event()
        self._pending = None
        self._finished = False

    def __enter__(self):
        self._camera = cv2.VideoCapture(self._camera_index)
        try:
            if not self._camera.isOpened():
                raise RuntimeError(f"Could not open camera {self._camera_index}")
            self._reader = Thread(target=self._capture)
            self._reader.start()
        except BaseException:
            self._camera.release()
            raise
        return self

    def __exit__(self, *exc_info):
        self._stop.set()
        self._reader.join()
        self._camera.release()

    def _capture(self):
        timestamp_ms = -1
        try:
            while not self._stop.is_set():
                ok, frame = self._camera.read()
                if not ok:
                    break
                timestamp_ms = max(monotonic_ns() // 1_000_000, timestamp_ms + 1)
                with self._condition:
                    # Replace any unread frame so tracking never builds up a queue.
                    self._pending = frame, timestamp_ms
                    self._condition.notify()
        finally:
            with self._condition:
                self._finished = True
                self._condition.notify()

    def __iter__(self):
        while True:
            with self._condition:
                self._condition.wait_for(
                    lambda: self._pending is not None or self._finished
                )
                if self._pending is None:
                    return
                frame = self._pending
                self._pending = None
            yield frame
