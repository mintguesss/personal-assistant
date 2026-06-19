# modules/drink_detector.py
from ultralytics import YOLO
import cv2
import mediapipe as mp
import time
import config

class DrinkDetector:
    """
    喝水動作偵測。

    主要判斷（手勢episode）：
    - 手腕/食指舉到嘴巴附近 → 開始計時
    - 手放下的瞬間結算，需同時滿足兩個條件才算喝了一次水：
      1. 停留時間介於 DRINK_CONFIRM_SECONDS ~ DRINK_MAX_HOLD_SECONDS
         （太短=揮手經過，太長=托下巴/休息）
      2. 停留期間 YOLO 曾在嘴巴附近偵測到「任何物體」
         （拿著容器=有物體；空手舉到嘴邊=沒有物體 → 不算）
         不限定 bottle/cup 類別：黑色水壺等 YOLO 認不出正確類別的容器，
         低信心值下通常仍會被偵測成「某種物體」。

    輔助判斷：YOLO 明確偵測到 bottle/cup 貼在嘴上持續一定時間 → 直接算喝水。
    """

    DRINK_OBJECTS = ['bottle', 'cup', 'wine glass']  # COCO類別中的飲用容器

    # 手勢中斷的容忍時間（秒）：Pose 偶爾閃斷不會把一次喝水拆成兩段
    GESTURE_GAP_TOLERANCE = 0.7

    def __init__(self):
        print("[Drink] 正在載入 YOLOv11 模型...")
        self.yolo = YOLO("yolo11n.pt")  # nano版本，最輕量

        self.mp_pose = mp.solutions.pose
        self.pose = self.mp_pose.Pose(
            static_image_mode=False,
            model_complexity=0,  # 最輕量版本，只需要嘴巴/手的大略位置
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5
        )

        self.last_drink_time = None

        # 手勢episode追蹤（手舉到嘴邊 → 放下）
        self.gesture_start = None
        self.gesture_last_seen = None
        self.gesture_object_seen = False   # 這次停留期間，嘴邊是否出現過物體

        # 容器貼嘴的持續追蹤
        self.cup_start = None

        # YOLO 結果快取（每秒最多跑一次，省資源）
        self.last_yolo_time = 0
        self.cached_objects = []  # [(x1, y1, x2, y2, cls_name), ...] 所有非人物體
        print("[Drink] 模型載入完成")

    def process(self, frame):
        """
        回傳：
        {
            "is_drinking": bool,           # 這一幀「確認」喝了一次水（手放下的瞬間觸發）
            "drink_detected_now": bool,    # 這一幀偵測到喝水手勢/容器貼嘴
            "hand_at_mouth": bool,
            "hand_hold_seconds": float,    # 手已在嘴邊停留幾秒
            "object_at_mouth": list[str],  # 目前嘴邊偵測到的物體（空手時應為空）
            "cup_at_mouth": bool,
            "objects": list[str],          # YOLO 在整個畫面看到的飲用容器
            "seconds_since_last_drink": float or None
        }
        """
        now = time.time()
        h, w = frame.shape[:2]
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

        # === YOLO 偵測物體（每秒最多跑一次，結果快取）===
        if now - self.last_yolo_time >= 1.0:
            self.last_yolo_time = now
            self.cached_objects = []
            for r in self.yolo(frame, verbose=False, conf=config.DRINK_YOLO_CONF):
                for box in r.boxes:
                    cls_name = self.yolo.names[int(box.cls)]
                    if cls_name == 'person':
                        continue
                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                    self.cached_objects.append((x1, y1, x2, y2, cls_name))

        # === Pose 偵測手與嘴的位置 ===
        hand_at_mouth = False
        cup_at_mouth = False
        objects_at_mouth = []

        pose_results = self.pose.process(rgb)
        if pose_results.pose_landmarks:
            lm = pose_results.pose_landmarks.landmark
            # Pose 關鍵點索引：7/8=左右耳, 9/10=左右嘴角, 15/16=左右手腕, 19/20=左右食指
            mouth_x = (lm[9].x + lm[10].x) / 2
            mouth_y = (lm[9].y + lm[10].y) / 2
            ear_dist = abs(lm[7].x - lm[8].x) or 0.1  # 用耳距當距離比例尺（隨遠近縮放）

            threshold = ear_dist * config.DRINK_HAND_MOUTH_FACTOR
            for idx in (15, 16, 19, 20):
                p = lm[idx]
                if p.visibility < 0.3:
                    continue
                dist = ((p.x - mouth_x) ** 2 + (p.y - mouth_y) ** 2) ** 0.5
                if dist < threshold:
                    hand_at_mouth = True
                    break

            # 嘴巴附近的物體（box 外擴20%後包含嘴巴座標）
            mx, my = mouth_x * w, mouth_y * h
            for (x1, y1, x2, y2, cls_name) in self.cached_objects:
                pad_x = (x2 - x1) * 0.2
                pad_y = (y2 - y1) * 0.2
                if (x1 - pad_x) < mx < (x2 + pad_x) and (y1 - pad_y) < my < (y2 + pad_y):
                    objects_at_mouth.append(cls_name)
                    if cls_name in self.DRINK_OBJECTS:
                        cup_at_mouth = True

        is_drinking = False
        hand_hold_seconds = 0.0

        # === 訊號1：手勢episode判斷（手放下的瞬間結算）===
        if hand_at_mouth:
            if self.gesture_start is None:
                self.gesture_start = now
                self.gesture_object_seen = False
            self.gesture_last_seen = now
            hand_hold_seconds = now - self.gesture_start
            if objects_at_mouth:
                self.gesture_object_seen = True
        elif self.gesture_start is not None:
            if now - self.gesture_last_seen > self.GESTURE_GAP_TOLERANCE:
                # 手已確定放下 → 結算這次停留
                duration = self.gesture_last_seen - self.gesture_start
                object_seen = self.gesture_object_seen
                self.gesture_start = None
                self.gesture_last_seen = None
                self.gesture_object_seen = False
                if (config.DRINK_CONFIRM_SECONDS <= duration <= config.DRINK_MAX_HOLD_SECONDS
                        and object_seen):
                    is_drinking = True
            else:
                # 短暫閃斷，視為還在嘴邊
                hand_hold_seconds = now - self.gesture_start

        # === 訊號2：明確的飲用容器貼嘴持續一定時間 → 直接算喝水 ===
        if cup_at_mouth:
            if self.cup_start is None:
                self.cup_start = now
            if now - self.cup_start >= config.DRINK_CONFIRM_SECONDS:
                is_drinking = True
        else:
            self.cup_start = None

        if is_drinking:
            self.last_drink_time = now

        return {
            "is_drinking": is_drinking,
            "drink_detected_now": hand_at_mouth or cup_at_mouth,
            "hand_at_mouth": hand_at_mouth,
            "hand_hold_seconds": hand_hold_seconds,
            "object_at_mouth": objects_at_mouth,
            "cup_at_mouth": cup_at_mouth,
            "objects": [o[4] for o in self.cached_objects if o[4] in self.DRINK_OBJECTS],
            "seconds_since_last_drink": (now - self.last_drink_time) if self.last_drink_time else None
        }
