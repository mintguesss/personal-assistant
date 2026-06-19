# modules/posture.py
import mediapipe as mp
import cv2
import time
import config

class PostureDetector:
    """
    使用 MediaPipe Pose 偵測姿勢問題。

    1. 駝背/不良坐姿（多重訊號判斷）：
       啟動後先收集幾秒鐘的「正常坐姿」作為基準，之後比較目前姿勢與基準的差異：
       - 訊號1：耳肩高度差明顯縮小（頭往前傾）
       - 訊號2：鼻子位置明顯下降（整個人垮下去）
       - 訊號3：臉部明顯變大（身體前傾靠近螢幕）
       - 訊號4：身體/頭部明顯左右側傾（歪坐、靠扶手、肩膀傾斜）
       至少 SLOUCH_SIGNALS_REQUIRED 個訊號同時成立並持續一段時間 → 判定駝背；
       或者「任一」訊號持續超過 SLOUCH_SINGLE_SIGNAL_DURATION 秒 → 也會提醒
       （輕微但長時間維持的不良姿勢）。

    2. 頭部太靠近螢幕：臉部寬度佔畫面比例。
       臉貼太近時 MediaPipe 臉部偵測常會失效，此時改用 Pose 的左右耳距離估算臉寬，
       兩者都偵測不到時則沿用先前的「太近」計時（不重置）。
    """

    def __init__(self):
        self.mp_pose = mp.solutions.pose
        self.mp_face = mp.solutions.face_detection

        self.pose = self.mp_pose.Pose(
            static_image_mode=False,
            model_complexity=1,
            smooth_landmarks=True,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5
        )
        self.face_detection = self.mp_face.FaceDetection(
            model_selection=0,
            min_detection_confidence=0.5
        )

        self.slouch_start = None
        self.weak_slouch_start = None  # 任一訊號持續的起始時間
        self.too_close_start = None

        # 駝背基準校正（啟動後前幾秒收集正常坐姿數值）
        self.baseline = None
        self.calib_samples = []
        self.calib_start = None

    def process(self, frame):
        """
        處理一幀，回傳：
        {
            "is_slouching": bool,
            "is_too_close": bool,
            "slouch_seconds": float,
            "too_close_seconds": float,
            "shoulder_ear_diff": float,
            "face_size_ratio": float,
            "slouch_signals": int,    # 目前成立的駝背訊號數（0~3）
            "calibrated": bool        # 基準校正是否完成
        }
        """
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        now = time.time()

        result = {
            "is_slouching": False,
            "is_too_close": False,
            "slouch_seconds": 0,
            "too_close_seconds": 0,
            "shoulder_ear_diff": 0,
            "face_size_ratio": 0,
            "slouch_signals": 0,
            "side_lean": 0,
            "body_shift": 0,
            "calibrated": self.baseline is not None,
            "ratio_source": "none"   # 臉部比例的來源：face=臉部偵測, ears=耳距估算, none=都偵測不到
        }

        pose_results = self.pose.process(rgb)
        face_results = self.face_detection.process(rgb)

        # === 臉部大小（太近偵測 + 駝背訊號3 共用）===
        face_ratio = None
        if face_results.detections:
            bbox = face_results.detections[0].location_data.relative_bounding_box
            face_ratio = bbox.width
            result["ratio_source"] = "face"
        elif pose_results.pose_landmarks:
            # 臉貼太近時臉部偵測常失效，改用左右耳距離估算臉寬
            lm = pose_results.pose_landmarks.landmark
            if lm[7].visibility > 0.5 and lm[8].visibility > 0.5:
                face_ratio = abs(lm[7].x - lm[8].x) * 0.8
                result["ratio_source"] = "ears"

        # === 姿勢關鍵點數值 ===
        metrics = None
        if pose_results.pose_landmarks:
            lm = pose_results.pose_landmarks.landmark
            # MediaPipe Pose 關鍵點索引：0=鼻子, 7=左耳, 8=右耳, 11=左肩, 12=右肩
            avg_ear_y = (lm[7].y + lm[8].y) / 2
            avg_shoulder_y = (lm[11].y + lm[12].y) / 2
            shoulder_mid_x = (lm[11].x + lm[12].x) / 2
            shoulder_width = abs(lm[11].x - lm[12].x) or 0.1  # 用肩寬當距離比例尺
            # y值越大代表越低（圖像座標系）
            metrics = {
                "diff": avg_shoulder_y - avg_ear_y,  # 耳肩高度差，駝背時會縮小
                "nose_y": lm[0].y,                   # 鼻子高度，垮下去時會變大
                # 頭部相對肩膀中心的左右偏移（佔肩寬比例），歪坐時會變大
                "lateral": (lm[0].x - shoulder_mid_x) / shoulder_width,
                # 頭部側傾程度（左右耳高度差佔肩寬比例），歪頭時會變大
                "roll": abs(lm[7].y - lm[8].y) / shoulder_width,
                # 肩膀線傾斜程度（左右肩高度差佔肩寬比例），身體歪一邊時就算頭沒動也會變大
                "shoulder_tilt": abs(lm[11].y - lm[12].y) / shoulder_width,
                # 身體中心位置（肩膀中點x），整個人平移過去（肩平頭正但脊椎彎）時會偏離基準
                "center_x": shoulder_mid_x,
                "shoulder_width": shoulder_width
            }
            result["shoulder_ear_diff"] = metrics["diff"]
            result["side_lean"] = metrics["lateral"]

        # === 基準姿勢校正（駝背偵測關閉時跳過）===
        if config.ENABLE_SLOUCH and self.baseline is None and metrics is not None:
            if self.calib_start is None:
                self.calib_start = now
                print(f"[Posture] 開始校正基準姿勢，請坐正 {config.SLOUCH_CALIBRATION_SECONDS} 秒...")
            self.calib_samples.append(
                (metrics["diff"], metrics["nose_y"], face_ratio if face_ratio else 0,
                 metrics["lateral"], metrics["roll"], metrics["shoulder_tilt"],
                 metrics["center_x"])
            )
            if now - self.calib_start >= config.SLOUCH_CALIBRATION_SECONDS:
                n = len(self.calib_samples)
                self.baseline = {
                    "diff": sum(s[0] for s in self.calib_samples) / n,
                    "nose_y": sum(s[1] for s in self.calib_samples) / n,
                    "face_ratio": sum(s[2] for s in self.calib_samples) / n,
                    "lateral": sum(s[3] for s in self.calib_samples) / n,
                    "roll": sum(s[4] for s in self.calib_samples) / n,
                    "shoulder_tilt": sum(s[5] for s in self.calib_samples) / n,
                    "center_x": sum(s[6] for s in self.calib_samples) / n
                }
                self.calib_samples = []
                result["calibrated"] = True
                print(
                    f"[Posture] 基準校正完成：耳肩差={self.baseline['diff']:.3f}, "
                    f"鼻子高度={self.baseline['nose_y']:.3f}, 臉部比例={self.baseline['face_ratio']:.3f}, "
                    f"左右偏移={self.baseline['lateral']:.2f}"
                )

        # === 駝背偵測（多重訊號，需要基準完成後才開始判斷）===
        if self.baseline is not None and metrics is not None:
            signals = 0
            # 訊號1：耳肩高度差縮小（頭前傾）
            if metrics["diff"] < self.baseline["diff"] * config.SLOUCH_DIFF_RATIO:
                signals += 1
            # 訊號2：鼻子位置下降（身體垮下去）
            if metrics["nose_y"] > self.baseline["nose_y"] + config.SLOUCH_NOSE_DROP:
                signals += 1
            # 訊號3：臉變大（身體前傾靠近螢幕）
            if (face_ratio is not None and self.baseline["face_ratio"] > 0
                    and face_ratio > self.baseline["face_ratio"] * config.SLOUCH_FACE_GROW):
                signals += 1
            # 訊號4：左右側傾（頭偏離肩膀中心 / 頭歪斜 / 肩膀線傾斜 / 整個人平移，任一成立）
            body_shift = abs(metrics["center_x"] - self.baseline["center_x"]) / metrics["shoulder_width"]
            if (abs(metrics["lateral"] - self.baseline["lateral"]) > config.SLOUCH_SIDE_LEAN
                    or metrics["roll"] - self.baseline["roll"] > config.SLOUCH_HEAD_TILT
                    or metrics["shoulder_tilt"] - self.baseline["shoulder_tilt"] > config.SLOUCH_SHOULDER_TILT
                    or body_shift > config.SLOUCH_BODY_SHIFT):
                signals += 1
            result["body_shift"] = body_shift

            result["slouch_signals"] = signals

            # 判定A：足夠多的訊號同時成立並持續一段時間
            if signals >= config.SLOUCH_SIGNALS_REQUIRED:
                if self.slouch_start is None:
                    self.slouch_start = now
                slouch_sec = now - self.slouch_start
                result["is_slouching"] = slouch_sec > config.SLOUCH_DURATION_THRESHOLD
                result["slouch_seconds"] = slouch_sec
            else:
                self.slouch_start = None

            # 判定B：任一訊號長時間持續（輕微但一直維持的不良姿勢）
            if signals >= 1:
                if self.weak_slouch_start is None:
                    self.weak_slouch_start = now
                weak_sec = now - self.weak_slouch_start
                if weak_sec > config.SLOUCH_SINGLE_SIGNAL_DURATION:
                    result["is_slouching"] = True
                    result["slouch_seconds"] = max(result["slouch_seconds"], weak_sec)
            else:
                self.weak_slouch_start = None

        # === 頭部距離偵測 ===
        if face_ratio is not None:
            result["face_size_ratio"] = face_ratio
            if face_ratio > config.FACE_SIZE_TOO_CLOSE:
                if self.too_close_start is None:
                    self.too_close_start = now
            else:
                self.too_close_start = None
        # 臉與姿勢都偵測不到時（常見於臉整個貼到鏡頭前），沿用先前的計時不重置

        if self.too_close_start is not None:
            too_close_sec = now - self.too_close_start
            result["too_close_seconds"] = too_close_sec
            result["is_too_close"] = too_close_sec > config.TOO_CLOSE_DURATION_THRESHOLD

        return result
