# modules/face_focus.py
import cv2
import mediapipe as mp
import numpy as np
import time
import config

class FocusDetector:
    """
    使用 MediaPipe FaceMesh 偵測頭部姿態與眼睛狀態，判斷使用者是否專注於螢幕。

    原理：
    - 頭部姿態：從臉部關鍵點計算 yaw（左右）/ pitch（上下）角度，超過閾值代表看別處
      （pitch 上下閾值分開設定，低頭看手機通常角度不大，需要更靈敏）
    - 眼睛閉合：眼睛開合度（上下眼皮距離/眼寬）低於閾值 → 閉眼（瞇眼睡覺/發呆）
    - 視線偏移：虹膜在眼眶中的水平位置偏離中央 → 頭沒動但眼睛在看旁邊
    - 以上任一成立且連續超過 DISTRACTION_THRESHOLD 秒 → 視為分心
    """

    def __init__(self):
        self.mp_face_mesh = mp.solutions.face_mesh
        self.face_mesh = self.mp_face_mesh.FaceMesh(
            max_num_faces=1,
            refine_landmarks=True,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5
        )

        # 用於計算頭部姿態的3D臉部模型關鍵點（標準化座標）
        self.face_3d_model = np.array([
            [0.0, 0.0, 0.0],           # 鼻尖 (關鍵點1)
            [0.0, -330.0, -65.0],      # 下巴 (關鍵點152)
            [-225.0, 170.0, -135.0],   # 左眼角 (關鍵點263)
            [225.0, 170.0, -135.0],    # 右眼角 (關鍵點33)
            [-150.0, -150.0, -125.0],  # 左嘴角 (關鍵點287)
            [150.0, -150.0, -125.0]    # 右嘴角 (關鍵點57)
        ], dtype=np.float64)

        # 對應的關鍵點索引
        self.landmark_ids = [1, 152, 263, 33, 287, 57]

        self.distraction_start = None
        self.absence_start = None
        self.focus_session_start = time.time()

    def _get_head_pose(self, landmarks, frame_w, frame_h):
        """
        計算頭部姿態（yaw, pitch, roll），單位：度
        """
        face_2d = []
        for idx in self.landmark_ids:
            lm = landmarks[idx]
            x = int(lm.x * frame_w)
            y = int(lm.y * frame_h)
            face_2d.append([x, y])

        face_2d = np.array(face_2d, dtype=np.float64)

        # 相機內部參數（估算值）
        focal_length = frame_w
        cam_matrix = np.array([
            [focal_length, 0, frame_w / 2],
            [0, focal_length, frame_h / 2],
            [0, 0, 1]
        ], dtype=np.float64)
        dist_coeffs = np.zeros((4, 1), dtype=np.float64)

        success, rot_vec, trans_vec = cv2.solvePnP(
            self.face_3d_model, face_2d, cam_matrix, dist_coeffs
        )
        if not success:
            return None, None, None

        rmat, _ = cv2.Rodrigues(rot_vec)
        angles, _, _, _, _, _ = cv2.RQDecomp3x3(rmat)

        # cv2.RQDecomp3x3 回傳的角度單位已經是「度」，不需再乘以360
        yaw = angles[1]    # 左右
        pitch = angles[0]  # 上下
        roll = angles[2]   # 傾斜

        return yaw, pitch, roll

    def _get_eye_state(self, lm):
        """
        回傳 (ear, gaze)：
        - ear：眼睛開合度（上下眼皮距離/眼寬，雙眼平均），閉眼時趨近0
        - gaze：虹膜在眼眶中的水平位置（0~1，0.5=正中，雙眼平均）
        """
        def eye_open_ratio(upper, lower, c1, c2):
            v = abs(lm[upper].y - lm[lower].y)
            h = abs(lm[c1].x - lm[c2].x) or 1e-6
            return v / h

        # 左眼：上眼皮159/下眼皮145/眼角33,133；右眼：386/374/362,263
        ear = (eye_open_ratio(159, 145, 33, 133) +
               eye_open_ratio(386, 374, 362, 263)) / 2

        def iris_ratio(iris, c1, c2):
            denom = (lm[c2].x - lm[c1].x) or 1e-6
            return (lm[iris].x - lm[c1].x) / denom

        # 虹膜中心：左眼468、右眼473（refine_landmarks=True 才有）
        gaze = (iris_ratio(468, 33, 133) + iris_ratio(473, 362, 263)) / 2

        return ear, gaze

    def process(self, frame):
        """
        處理一幀，回傳狀態字典：
        {
            "state": "focused" / "distracted" / "absent",
            "distraction_seconds": float,
            "absence_seconds": float,
            "yaw": float,
            "pitch": float,
            "face_detected": bool
        }
        """
        frame_h, frame_w = frame.shape[:2]
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = self.face_mesh.process(rgb)

        now = time.time()

        if not results.multi_face_landmarks:
            # 偵測不到臉
            if self.absence_start is None:
                self.absence_start = now
            self.distraction_start = None

            absence_sec = now - self.absence_start
            state = "absent" if absence_sec > config.FOCUS_ABSENCE_THRESHOLD else "focused"

            return {
                "state": state,
                "looking": False,
                "distraction_seconds": 0,
                "absence_seconds": absence_sec,
                "yaw": 0, "pitch": 0,
                "face_detected": False
            }

        # 偵測到臉
        self.absence_start = None
        landmarks = results.multi_face_landmarks[0].landmark
        yaw, pitch, roll = self._get_head_pose(landmarks, frame_w, frame_h)

        if yaw is None:
            return {"state": "focused", "looking": True, "face_detected": True, "yaw": 0, "pitch": 0,
                    "eyes_closed": False, "eye_gaze": 0.5,
                    "distraction_seconds": 0, "absence_seconds": 0}

        # 眼睛狀態
        ear, gaze = self._get_eye_state(landmarks)
        eyes_closed = ear < config.EYE_CLOSED_RATIO
        # 閉眼時虹膜位置不可靠，不判斷視線偏移
        gaze_off = (not eyes_closed) and abs(gaze - 0.5) > config.EYE_GAZE_OFFSET

        # 判斷是否看著螢幕：
        # - 頭部角度在容忍範圍內（低頭 pitch 為負，閾值與抬頭分開設定）
        # - 眼睛有張開、視線沒有明顯偏向兩側
        head_ok = (abs(yaw) < config.GAZE_YAW_THRESHOLD and
                   -config.GAZE_PITCH_DOWN_THRESHOLD < pitch < config.GAZE_PITCH_UP_THRESHOLD)
        is_looking = head_ok and not eyes_closed and not gaze_off

        if not is_looking:
            if self.distraction_start is None:
                self.distraction_start = now
            distraction_sec = now - self.distraction_start
            state = "distracted" if distraction_sec > config.DISTRACTION_THRESHOLD else "focused"
        else:
            self.distraction_start = None
            distraction_sec = 0
            state = "focused"

        return {
            "state": state,
            "looking": is_looking,
            "distraction_seconds": distraction_sec,
            "absence_seconds": 0,
            "yaw": yaw,
            "pitch": pitch,
            "eyes_closed": eyes_closed,
            "eye_ear": ear,
            "eye_gaze": gaze,
            "face_detected": True
        }

    def get_focus_session_minutes(self):
        """回傳目前已專注的時間（分鐘），供番茄鐘使用"""
        return (time.time() - self.focus_session_start) / 60

    def reset_focus_session(self):
        """重置番茄鐘計時器"""
        self.focus_session_start = time.time()
