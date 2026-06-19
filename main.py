# main.py
import cv2
import time
import schedule

from modules.camera import CameraManager
from modules.face_focus import FocusDetector
from modules.posture import PostureDetector
from modules.emotion import EmotionDetector
from modules.drink_detector import DrinkDetector
from modules.notifier import Notifier
from logger.emotion_log import EmotionLogger
import config

class PersonalAssistant:
    def __init__(self):
        print("=== 個人助理 啟動中 ===")
        enabled = [name for name, on in [
            ("專注", config.ENABLE_FOCUS), ("駝背", config.ENABLE_SLOUCH),
            ("太近", config.ENABLE_TOO_CLOSE), ("情緒", config.ENABLE_EMOTION),
            ("喝水", config.ENABLE_DRINK)
        ] if on]
        print(f"啟用的功能：{'、'.join(enabled) if enabled else '（全部關閉）'}")

        self.camera = CameraManager()
        self.focus_detector = FocusDetector() if config.ENABLE_FOCUS else None
        self.posture_detector = PostureDetector() if (config.ENABLE_SLOUCH or config.ENABLE_TOO_CLOSE) else None
        # 情緒/喝水模型較大，沒開啟就不載入，加快啟動
        self.emotion_detector = EmotionDetector() if config.ENABLE_EMOTION else None
        self.drink_detector = DrinkDetector() if config.ENABLE_DRINK else None
        self.notifier = Notifier()
        self.emotion_logger = EmotionLogger()

        self.running = False
        self.last_drink_reminder = time.time()
        self.last_status_print = time.time()

        self.last_focus_result = {
            "state": "focused",
            "looking": True,
            "distraction_seconds": 0,
            "absence_seconds": 0,
            "yaw": 0,
            "pitch": 0,
            "face_detected": False
        }
        self.last_posture_result = {
            "is_slouching": False,
            "is_too_close": False,
            "slouch_seconds": 0,
            "too_close_seconds": 0,
            "shoulder_ear_diff": 0,
            "face_size_ratio": 0,
            "slouch_signals": 0,
            "calibrated": False
        }
        self.last_emotion_result = {"label": "neutral", "score": 1.0, "all_scores": {}}
        self.last_drink_result = {
            "is_drinking": False,
            "drink_detected_now": False,
            "hand_at_mouth": False,
            "hand_hold_seconds": 0.0,
            "object_at_mouth": [],
            "cup_at_mouth": False,
            "objects": [],
            "seconds_since_last_drink": None
        }

        # 每天結束時自動產生情緒圖表
        schedule.every().day.at("23:55").do(self.emotion_logger.generate_daily_chart)

    def process_loop(self):
        """主要處理迴圈"""
        self.camera.start()
        self.running = True

        print("=== 個人助理已啟動，按 Q 鍵結束 ===")

        frame_count = 0
        while self.running:
            ret, frame = self.camera.read_frame()
            if not ret:
                print("[Main] 無法讀取鏡頭畫面")
                time.sleep(0.1)
                continue

            frame_count += 1

            # === 1. 專注/發呆偵測（每幀都跑，很快）===
            if config.ENABLE_FOCUS:
                focus_result = self.focus_detector.process(frame)
                self.last_focus_result = focus_result

                if focus_result["state"] == "distracted":
                    self.notifier.notify_distracted(focus_result["distraction_seconds"])

                # 番茄鐘：專注超過設定時間提醒休息
                focus_session_minutes = self.focus_detector.get_focus_session_minutes()
                if focus_session_minutes >= config.FOCUS_SESSION_MINUTES:
                    self.notifier.notify_break(focus_session_minutes)
                    self.focus_detector.reset_focus_session()

            # === 2. 姿勢偵測（每3幀跑一次）===
            if self.posture_detector and frame_count % 3 == 0:
                posture_result = self.posture_detector.process(frame)
                self.last_posture_result = posture_result

                if config.ENABLE_SLOUCH and posture_result["is_slouching"]:
                    self.notifier.notify_slouching(posture_result["slouch_seconds"])

                if config.ENABLE_TOO_CLOSE and posture_result["is_too_close"]:
                    self.notifier.notify_too_close()

            # === 3. 情緒辨識（內建每2秒才跑一次）===
            if config.ENABLE_EMOTION and frame_count % 5 == 0:
                emotion_result = self.emotion_detector.process(frame)
                self.last_emotion_result = emotion_result
                self.emotion_logger.log(
                    emotion_result,
                    interval_seconds=config.EMOTION_LOG_INTERVAL * 60
                )

            # === 4. 喝水偵測（每3幀跑一次；YOLO 在模組內部有快取，不會每次都跑）===
            if config.ENABLE_DRINK and frame_count % 3 == 0:
                drink_result = self.drink_detector.process(frame)
                self.last_drink_result = drink_result

                if drink_result["is_drinking"]:
                    self.notifier.reset_drink_timer()

                # 定時喝水提醒
                now = time.time()
                if now - self.last_drink_reminder >= config.DRINK_REMINDER_INTERVAL * 60:
                    self.notifier.notify_drink()
                    self.last_drink_reminder = now

            # === 5. 執行排程任務 ===
            schedule.run_pending()

            # === 6. 定期在終端機輸出目前偵測狀態（除錯用）===
            self._print_status()

            # === 顯示狀態（除錯用，背景執行時可關閉）===
            self._draw_debug_overlay(frame)
            cv2.imshow("Personal Assistant - Debug View", frame)

            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                print("[Main] 使用者按下 Q，結束程式")
                break
            elif key == ord('c'):
                # 按 C 產生今日情緒圖表
                path = self.emotion_logger.generate_daily_chart()
                if path:
                    print(f"圖表已產生：{path}")

        self.stop()

    def _print_status(self):
        """每隔 STATUS_PRINT_INTERVAL 秒在終端機輸出一次目前所有偵測結果"""
        now = time.time()
        if now - self.last_status_print < config.STATUS_PRINT_INTERVAL:
            return
        self.last_status_print = now

        focus = self.last_focus_result
        posture = self.last_posture_result
        emotion = self.last_emotion_result
        drink = self.last_drink_result

        parts = []
        if config.ENABLE_FOCUS:
            parts.append(
                f"focus={focus['state']} looking={focus.get('looking', '?')} "
                f"away={focus['distraction_seconds']:.0f}s/{config.DISTRACTION_THRESHOLD}s "
                f"(yaw={focus['yaw']:.1f}, pitch={focus['pitch']:.1f}, "
                f"ear={focus.get('eye_ear', 0):.2f}, gaze={focus.get('eye_gaze', 0.5):.2f})"
            )
        if config.ENABLE_SLOUCH:
            slouch_info = (
                f"signals={posture['slouch_signals']}/{config.SLOUCH_SIGNALS_REQUIRED} "
                f"(diff={posture['shoulder_ear_diff']:.3f}, lean={posture.get('side_lean', 0):.2f}, shift={posture.get('body_shift', 0):.2f})"
                if posture.get("calibrated") else "校正中..."
            )
            parts.append(f"slouch: {slouch_info}")
        if config.ENABLE_TOO_CLOSE:
            parts.append(
                f"face_ratio={posture['face_size_ratio']:.3f} (th={config.FACE_SIZE_TOO_CLOSE}, "
                f"src={posture.get('ratio_source', '?')}, close_sec={posture['too_close_seconds']:.1f})"
            )
        if config.ENABLE_EMOTION:
            top3 = sorted(emotion.get("all_scores", {}).items(), key=lambda x: -x[1])[:3]
            top3_str = ", ".join(f"{k}={v:.2f}" for k, v in top3) or f"{emotion['label']}={emotion['score']:.2f}"
            parts.append(f"emotion: {top3_str} (pout={emotion.get('pout', 0):.2f})")
        if config.ENABLE_DRINK:
            parts.append(
                f"drink: hand@mouth={drink.get('hand_at_mouth', False)} "
                f"hold={drink.get('hand_hold_seconds', 0):.1f}s "
                f"obj@mouth={drink.get('object_at_mouth', [])} "
                f"drinking={drink['is_drinking']}"
            )

        if parts:
            print("[Status] " + " | ".join(parts))

    def _draw_debug_overlay(self, frame):
        """在畫面上顯示即時數值（除錯/校正用）"""
        focus = self.last_focus_result
        posture = self.last_posture_result
        y = 30

        if config.ENABLE_FOCUS:
            color = {
                "focused": (0, 255, 0),
                "distracted": (0, 165, 255),
                "absent": (0, 0, 255)
            }.get(focus["state"], (255, 255, 255))

            cv2.putText(frame, f"State: {focus['state']}", (10, y),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)
            y += 25
            cv2.putText(frame, f"Yaw: {focus['yaw']:.1f}  Pitch: {focus['pitch']:.1f}",
                        (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
            y += 25

        if config.ENABLE_SLOUCH:
            if posture.get("calibrated"):
                slouch_text = (f"Slouch signals: {posture['slouch_signals']} (need {config.SLOUCH_SIGNALS_REQUIRED})"
                               f"  Diff: {posture['shoulder_ear_diff']:.3f}")
                slouch_color = (0, 165, 255) if posture['slouch_signals'] >= config.SLOUCH_SIGNALS_REQUIRED else (255, 255, 255)
            else:
                slouch_text = "Slouch: calibrating... (sit straight)"
                slouch_color = (0, 255, 255)
            cv2.putText(frame, slouch_text,
                        (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, slouch_color, 1)
            y += 25

        if config.ENABLE_TOO_CLOSE:
            too_close = posture['face_size_ratio'] > config.FACE_SIZE_TOO_CLOSE
            ratio_color = (0, 0, 255) if too_close else (255, 255, 255)
            cv2.putText(frame,
                        f"Face Ratio: {posture['face_size_ratio']:.3f} (th {config.FACE_SIZE_TOO_CLOSE}, src {posture.get('ratio_source', '?')})",
                        (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, ratio_color, 1)
            y += 25

    def stop(self):
        self.running = False
        self.camera.stop()
        cv2.destroyAllWindows()
        print("=== 個人助理已關閉 ===")


if __name__ == "__main__":
    assistant = PersonalAssistant()
    try:
        assistant.process_loop()
    except KeyboardInterrupt:
        assistant.stop()
