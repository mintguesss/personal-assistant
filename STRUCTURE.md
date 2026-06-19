# 專案結構

```
Personal_Assistant/
├── main.py                  # 主程式入口（主迴圈、各模組調度、debug 視窗與狀態輸出）
├── config.py                # 所有設定值（功能開關、閾值、時間間隔等）
├── run_background.pyw       # 背景執行用（不開啟黑色視窗）
├── modules/
│   ├── camera.py            # 鏡頭管理
│   ├── face_focus.py        # 專注偵測（頭部姿態 / 閉眼 / 視線）＋番茄鐘計時
│   ├── posture.py           # 姿勢偵測（基準校正 + 多訊號駝背、太近）
│   ├── emotion.py           # 情緒辨識（臉部裁切 + 權重補償 + 嘟嘴特徵）
│   ├── drink_detector.py    # 喝水偵測（手勢時間模式 + 嘴邊物體）
│   └── notifier.py          # 通知系統（冷卻機制、AppUserModelID）
├── logger/
│   └── emotion_log.py       # 情緒日誌記錄（時段平均分佈）與每日圖表
├── data/
│   └── emotion_log.csv      # 情緒記錄儲存（執行後自動產生）
├── assets/                  # 圖片等靜態資源
├── docs/
│   ├── CONFIG.md            # 設定與調校說明（config.py 完整閾值表）
│   └── TROUBLESHOOTING.md   # 常見問題排解
├── STRUCTURE.md             # 本檔
├── SETUP_NOTES.md           # 系統環境設定與手動安裝步驟
├── README.md
└── requirements.txt
```

## 模組職責

| 模組 | 核心職責 |
| --- | --- |
| `main.py` | 讀取鏡頭逐幀分發給各偵測模組、整合結果、觸發通知、繪製 debug 視窗、定期輸出狀態 |
| `modules/camera.py` | 封裝 OpenCV 鏡頭開關與讀幀 |
| `modules/face_focus.py` | MediaPipe FaceMesh + `solvePnP` 頭部姿態、EAR 閉眼、虹膜視線；番茄鐘計時 |
| `modules/posture.py` | MediaPipe Pose/FaceDetection；啟動校正基準坐姿後以多訊號判斷不良坐姿與太近 |
| `modules/emotion.py` | MediaPipe 裁切臉部 → HuggingFace ViT 分類 → 類別權重與嘟嘴特徵修正 |
| `modules/drink_detector.py` | YOLOv11 物體偵測 + MediaPipe Pose 手/嘴位置，以手勢停留時間模式判定喝水 |
| `modules/notifier.py` | plyer 桌面通知，含各類型冷卻時間與 Windows 通知標頭修正 |
| `logger/emotion_log.py` | 以時段平均分佈寫入 CSV，並產生每日情緒佔比長條圖 |
