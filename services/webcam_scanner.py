"""Background-thread webcam QR scanner with Windows-safe decoding fallbacks."""

from __future__ import annotations

import base64
import threading
import time
from collections.abc import Callable

import cv2


class WebcamScanner:
    """Capture webcam frames and emit debounced static QR tokens."""

    def __init__(
        self,
        on_token_detected: Callable[[str], None],
        on_frame: Callable[[bytes], None] | None = None,
        debounce_seconds: float = 2.0,
        camera_index: int = 0,
    ) -> None:
        self.on_token_detected = on_token_detected
        self.on_frame = on_frame
        self.debounce_seconds = debounce_seconds
        self.camera_index = camera_index
        self._cap: cv2.VideoCapture | None = None
        self._thread: threading.Thread | None = None
        self._running = threading.Event()
        self._last_token = ""
        self._last_detection = 0.0

    def start(self) -> bool:
        """Open the camera and begin frame capture on a daemon thread."""
        if self._running.is_set():
            return True
        cap = cv2.VideoCapture(self.camera_index, cv2.CAP_DSHOW)
        if not cap.isOpened():
            cap.release()
            return False
        self._cap = cap
        self._running.set()
        self._thread = threading.Thread(target=self._capture_loop, daemon=True, name="FitnexWebcamScanner")
        self._thread.start()
        return True

    def stop(self) -> None:
        """Stop decoding and always release the webcam capture resource."""
        self._running.clear()
        cap = self._cap
        if cap is not None:
            cap.release()
        self._cap = None
        thread = self._thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=1.0)
        self._thread = None

    def _decode(self, frame) -> str | None:
        """Use pyzbar first, then fall back to OpenCV's QR detector."""
        try:
            from pyzbar.pyzbar import decode

            for result in decode(frame):
                token = result.data.decode("utf-8", errors="ignore").strip()
                if token:
                    return token
        except Exception:
            pass

        try:
            detected, values, _ = cv2.QRCodeDetector().detectAndDecode(frame)
            if detected and values:
                return str(values).strip()
        except Exception:
            pass
        return None

    def _capture_loop(self) -> None:
        """Read and preview frames, emitting debounced detected tokens."""
        while self._running.is_set():
            cap = self._cap
            if cap is None:
                break
            ok, frame = cap.read()
            if not ok:
                time.sleep(0.05)
                continue

            if self.on_frame:
                success, encoded = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
                if success:
                    jpeg_bytes = base64.b64encode(encoded.tobytes())
                    self.on_frame(jpeg_bytes)

            token = self._decode(frame)
            if token:
                now = time.monotonic()
                if token != self._last_token or now - self._last_detection >= self.debounce_seconds:
                    self._last_token = token
                    self._last_detection = now
                    self.on_token_detected(token)

            time.sleep(0.03)

        if self._cap is not None:
            self._cap.release()
            self._cap = None


__all__ = ["WebcamScanner"]
