# logger/emotion_log.py
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib
matplotlib.use('Agg')  # 非互動式後端，適合背景執行
matplotlib.rcParams['font.sans-serif'] = ['Microsoft JhengHei', 'Microsoft YaHei', 'SimHei']
matplotlib.rcParams['axes.unicode_minus'] = False
import os
import time
from datetime import datetime

import config

LOG_FILE = "data/emotion_log.csv"

class EmotionLogger:
    """
    記錄情緒狀態到 CSV，並可產生每日情緒圖表。

    記錄方式：期間內的每次辨識結果都會累積，每 interval_seconds 秒
    記錄一筆「這段時間的平均情緒分佈」（七種情緒各自的佔比），
    而不是只記當下分數最高的那一個。
    瞬間的誤判（例如喝水時杯子遮臉被判成 fear）會被平均稀釋掉。
    """

    COLUMNS = ["timestamp", "emotion", "score"] + config.EMOTION_LABELS

    def __init__(self):
        os.makedirs("data", exist_ok=True)
        if not os.path.exists(LOG_FILE):
            pd.DataFrame(columns=self.COLUMNS).to_csv(LOG_FILE, index=False)
        else:
            # 舊版格式（只有 timestamp,emotion,score）自動補上分佈欄位
            df = pd.read_csv(LOG_FILE)
            missing = [c for c in self.COLUMNS if c not in df.columns]
            if missing:
                for c in missing:
                    df[c] = None
                df[self.COLUMNS].to_csv(LOG_FILE, index=False)

        self.last_log_time = 0
        self._score_sums = {label: 0.0 for label in config.EMOTION_LABELS}
        self._sample_count = 0

    def log(self, emotion_result, interval_seconds=300):
        """
        每次呼叫都會累積樣本，每 interval_seconds 秒寫入一筆平均分佈。
        emotion_result: EmotionDetector.process() 的回傳值
        """
        # 累積本次辨識的分佈（正規化成佔比，權重調整後總和可能不是1）
        scores = emotion_result.get("all_scores") or {}
        if scores:
            total = sum(scores.values()) or 1.0
            for label, value in scores.items():
                if label in self._score_sums:
                    self._score_sums[label] += value / total
            self._sample_count += 1

        now = time.time()
        if now - self.last_log_time < interval_seconds:
            return
        if self._sample_count == 0:
            return

        self.last_log_time = now
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        avg = {label: self._score_sums[label] / self._sample_count
               for label in config.EMOTION_LABELS}
        dominant = max(avg, key=avg.get)

        row = {"timestamp": timestamp, "emotion": dominant, "score": round(avg[dominant], 4)}
        row.update({label: round(avg[label], 4) for label in config.EMOTION_LABELS})
        pd.DataFrame([row])[self.COLUMNS].to_csv(LOG_FILE, mode='a', header=False, index=False)

        top3 = sorted(avg.items(), key=lambda x: -x[1])[:3]
        top3_str = ", ".join(f"{k}={v:.0%}" for k, v in top3)
        print(f"[EmotionLog] 記錄情緒（過去{interval_seconds / 60:.0f}分鐘平均）：{top3_str}")

        # 重置累積，開始下一個窗口
        self._score_sums = {label: 0.0 for label in config.EMOTION_LABELS}
        self._sample_count = 0

    def generate_daily_chart(self, date_str=None):
        """
        產生今日情緒平均佔比長條圖，儲存為 PNG。
        date_str: "2026-01-01" 格式，不指定則為今天
        回傳儲存路徑
        """
        if date_str is None:
            date_str = datetime.now().strftime("%Y-%m-%d")

        df = pd.read_csv(LOG_FILE)
        df_today = df[df["timestamp"].str.startswith(date_str)]

        if df_today.empty:
            print(f"[EmotionLog] {date_str} 無記錄")
            return None

        colors = {
            "happy": "#FFD700",
            "neutral": "#87CEEB",
            "sad": "#6495ED",
            "angry": "#FF6347",
            "fear": "#9370DB",
            "disgust": "#90EE90",
            "surprise": "#FFA500"
        }

        # 新格式：取各情緒佔比的全日平均；舊資料（無分佈欄位）退回計次
        share_cols = [c for c in config.EMOTION_LABELS if c in df_today.columns]
        shares = df_today[share_cols].apply(pd.to_numeric, errors='coerce').mean().dropna()

        fig, ax = plt.subplots(figsize=(10, 5))
        if not shares.empty and shares.sum() > 0:
            shares = (shares / shares.sum() * 100).sort_values(ascending=False)
            bar_colors = [colors.get(e, "#CCCCCC") for e in shares.index]
            shares.plot(kind='bar', ax=ax, color=bar_colors, edgecolor='black')
            ax.set_ylabel("平均佔比 (%)", fontsize=12)
        else:
            emotion_counts = df_today["emotion"].value_counts()
            bar_colors = [colors.get(e, "#CCCCCC") for e in emotion_counts.index]
            emotion_counts.plot(kind='bar', ax=ax, color=bar_colors, edgecolor='black')
            ax.set_ylabel("次數", fontsize=12)

        ax.set_title(f"{date_str} 情緒記錄", fontsize=16)
        ax.set_xlabel("情緒", fontsize=12)
        ax.tick_params(axis='x', rotation=0)
        plt.tight_layout()

        save_path = f"data/emotion_{date_str}.png"
        plt.savefig(save_path, dpi=150)
        plt.close()
        print(f"[EmotionLog] 圖表已儲存：{save_path}")
        return save_path
