# modules/emotion.py
from transformers import pipeline
from PIL import Image
import mediapipe as mp
import cv2
import time
import config

class EmotionDetector:
    """
    使用 HuggingFace 預訓練模型進行情緒辨識。
    模型：trpakov/vit-face-expression
    輸出：angry, disgust, fear, happy, neutral, sad, surprise
    """

    def __init__(self, device=0):
        print("[Emotion] 正在載入情緒辨識模型（首次需下載，請稍候）...")
        self.classifier = pipeline(
            "image-classification",
            model="trpakov/vit-face-expression",
            device=device  # 0 = 使用GPU，-1 = 使用CPU
        )

        self.mp_face = mp.solutions.face_detection
        self.face_detection = self.mp_face.FaceDetection(
            model_selection=0,
            min_detection_confidence=0.5
        )

        # FaceMesh 用於嘴型偵測（嘟嘴/嘴角下垂 → 補強 sad/angry）
        self.mp_face_mesh = mp.solutions.face_mesh
        self.face_mesh = self.mp_face_mesh.FaceMesh(
            max_num_faces=1,
            refine_landmarks=False,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5
        )

        self.last_result = {"label": "neutral", "score": 1.0, "all_scores": {}, "pout": 0}
        self.last_process_time = 0
        self.process_interval = 2  # 每2秒才跑一次，節省資源
        print("[Emotion] 模型載入完成")

    def _crop_face(self, rgb):
        """偵測臉部並裁切（含邊界padding），找不到臉則回傳 None"""
        h, w = rgb.shape[:2]
        results = self.face_detection.process(rgb)
        if not results.detections:
            return None

        bbox = results.detections[0].location_data.relative_bounding_box
        pad = 0.2  # 額外保留一些邊界，避免裁得太緊

        x1 = max(0, int((bbox.xmin - bbox.width * pad) * w))
        y1 = max(0, int((bbox.ymin - bbox.height * pad) * h))
        x2 = min(w, int((bbox.xmin + bbox.width * (1 + pad)) * w))
        y2 = min(h, int((bbox.ymin + bbox.height * (1 + pad)) * h))

        if x2 <= x1 or y2 <= y1:
            return None

        return rgb[y1:y2, x1:x2]

    def _get_mouth_droop(self, rgb):
        """
        計算嘴角下垂程度（嘟嘴/癟嘴指標）：
        嘴角平均高度低於嘴唇中線多少（以嘴寬為比例尺）。
        正常約0上下，嘟嘴/嘴角下垂時為正且明顯變大。找不到臉回傳 None。
        """
        results = self.face_mesh.process(rgb)
        if not results.multi_face_landmarks:
            return None

        lm = results.multi_face_landmarks[0].landmark
        # FaceMesh 關鍵點：61=左嘴角, 291=右嘴角, 13=上唇內緣, 14=下唇內緣
        mouth_width = abs(lm[61].x - lm[291].x) or 1e-6
        corner_y = (lm[61].y + lm[291].y) / 2
        center_y = (lm[13].y + lm[14].y) / 2
        return (corner_y - center_y) / mouth_width

    def process(self, frame):
        """
        處理一幀，回傳情緒結果。
        為節省資源，每 process_interval 秒才實際執行一次，
        其餘時間回傳上一次結果。

        回傳：{"label": str, "score": float, "all_scores": dict}
        """
        now = time.time()
        if now - self.last_process_time < self.process_interval:
            return self.last_result

        self.last_process_time = now

        # 將 BGR 轉為 RGB，並裁切出臉部區域（模型是針對臉部特寫訓練的）
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        face = self._crop_face(rgb)
        if face is None:
            return self.last_result

        image = Image.fromarray(face)

        try:
            results = self.classifier(image)
            # 套用各類別權重後重新排名（模型對 sad/angry 較不敏感，可用權重補償）
            weights = getattr(config, "EMOTION_CLASS_WEIGHTS", {})
            all_scores = {
                r["label"]: r["score"] * weights.get(r["label"], 1.0)
                for r in results
            }

            # 嘟嘴/嘴角下垂 → 額外加倍 sad/angry（模型對這類表情不敏感，用幾何特徵補強）
            pout = self._get_mouth_droop(rgb)
            if pout is not None and pout > config.EMOTION_POUT_THRESHOLD:
                for label in ("sad", "angry"):
                    if label in all_scores:
                        all_scores[label] *= config.EMOTION_POUT_BOOST

            top_label = max(all_scores, key=all_scores.get)

            self.last_result = {
                "label": top_label,
                "score": all_scores[top_label],
                "all_scores": all_scores,
                "pout": pout if pout is not None else 0
            }
        except Exception as e:
            print(f"[Emotion] 偵測失敗: {e}")

        return self.last_result
