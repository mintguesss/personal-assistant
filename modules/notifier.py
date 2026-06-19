# modules/notifier.py
from plyer import notification
import ctypes
import time
import config

class Notifier:
    """
    發送 Windows 桌面通知，並防止重複發送（冷卻機制）。
    """

    def __init__(self):
        # 設定 AppUserModelID，避免 Windows 通知標頭顯示成「Python」
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(config.NOTIFICATION_TITLE)
        except Exception:
            pass

        self.last_notify_time = {}  # key: 通知類型, value: 上次發送時間
        self.cooldowns = {
            "focus": 300,        # 專注提醒冷卻5分鐘
            "posture": 300,      # 姿勢提醒冷卻5分鐘
            "drink": config.DRINK_REMINDER_INTERVAL * 60,  # 喝水提醒冷卻時間與提醒間隔一致
            "break": 600,        # 休息提醒冷卻10分鐘
            "too_close": config.NOTIFICATION_TIMEOUT,  # 太近幾乎不冷卻：上一則通知顯示完就立刻再跳，持續太近會一直提醒
        }

    def _can_notify(self, notify_type):
        """檢查冷卻時間是否已過"""
        now = time.time()
        last = self.last_notify_time.get(notify_type, 0)
        cooldown = self.cooldowns.get(notify_type, 60)
        return (now - last) >= cooldown

    def _send(self, notify_type, message, title=None):
        """發送通知（帶冷卻保護）"""
        if not self._can_notify(notify_type):
            return False

        try:
            notification.notify(
                title=title or config.NOTIFICATION_TITLE,
                message=message,
                timeout=config.NOTIFICATION_TIMEOUT
            )
            self.last_notify_time[notify_type] = time.time()
            print(f"[Notify] {notify_type}: {message}")
            return True
        except Exception as e:
            print(f"[Notify] 發送失敗: {e}")
            return False

    def notify_distracted(self, seconds):
        self._send("focus", f"你已經分心 {int(seconds)} 秒了，回來專注吧！")

    def notify_slouching(self, seconds):
        self._send("posture", f"注意姿勢！你已經姿勢不正 {int(seconds)} 秒，坐直一點！")

    def notify_too_close(self):
        self._send("too_close", "頭離螢幕太近了，請往後坐一點保護眼睛！")

    def notify_drink(self):
        self._send("drink", "該喝水了，記得補充水分！")

    def notify_break(self, minutes):
        self._send("break", f"你已專注 {int(minutes)} 分鐘，休息 5 分鐘讓眼睛放鬆一下！")

    def reset_drink_timer(self):
        """偵測到喝水動作時呼叫，重置喝水提醒計時"""
        self.last_notify_time["drink"] = time.time()
        print("[Notify] 偵測到喝水動作，喝水提醒計時重置")
