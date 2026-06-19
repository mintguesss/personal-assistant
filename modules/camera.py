# modules/camera.py
import cv2
import config

class CameraManager:
    """管理鏡頭的開啟、讀取、釋放"""

    def __init__(self):
        self.cap = None
        self.is_running = False

    def start(self):
        self.cap = cv2.VideoCapture(config.CAMERA_INDEX)
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, config.FRAME_WIDTH)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.FRAME_HEIGHT)
        self.cap.set(cv2.CAP_PROP_FPS, config.FPS)
        if not self.cap.isOpened():
            raise RuntimeError("無法開啟鏡頭，請確認鏡頭編號是否正確")
        self.is_running = True
        print("[Camera] 鏡頭已啟動")

    def read_frame(self):
        """讀取一幀，回傳 (success, frame)"""
        if self.cap is None or not self.is_running:
            return False, None
        ret, frame = self.cap.read()
        return ret, frame

    def stop(self):
        if self.cap:
            self.cap.release()
        self.is_running = False
        print("[Camera] 鏡頭已關閉")
