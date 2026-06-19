# 系統設定說明（給自己看）

這份文件記錄實際在這台電腦上要手動處理的事項，README.md 是給其他人看的使用說明，這份是「環境準備 / 機器特定設定」清單。

## 0. 專案位置（重要）

專案目前放在 **`C:\Users\a0311\Personal_Assistant`**（不在 OneDrive 的「桌面」資料夾下）。

原本放在 `C:\Users\a0311\OneDrive\桌面\Personal_Assistant\` 時，因為路徑中含有中文字「桌面」，會導致 `mediapipe` 在 Windows 上載入內建模型檔（`.tflite`/`.binarypb`）時報錯：
```
FileNotFoundError: The path does not exist.
```
（在 `FocusDetector()` / `PostureDetector()` 初始化時觸發，整個程式會直接崩潰、不會印出任何 traceback。）

**結論：專案資料夾與 `.venv` 都必須放在「不含中文字／非 ASCII 字元」的路徑下**，之後若要搬動或重新 clone，請避免放回 OneDrive 的中文同步資料夾（如「桌面」、「文件」等）。

## 1. Python 版本

- 目前用的是 **Python 3.9.8**，搭配 `mediapipe==0.10.9` 已驗證可行（見下方）。
- `mediapipe` 從 0.10.10 開始移除了舊版 `mp.solutions`（FaceMesh / Pose / FaceDetection）API，改用新的 Tasks API，所以 `requirements.txt` 已將版本鎖定為 `mediapipe==0.10.9`。**不要隨意升級 mediapipe**，否則 `face_focus.py` / `posture.py` / `drink_detector.py` 會因為 `AttributeError: module 'mediapipe' has no attribute 'solutions'` 而崩潰。
- 若要用更新版的 Python（3.10/3.11），需重新確認 `mediapipe==0.10.9` 是否有對應 wheel。

## 2. 建立虛擬環境（建議）

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

## 3. 需要手動安裝 / 確認的東西

### 3-1. Visual C++ Redistributable
`opencv-python`、`mediapipe`、`torch` 在 Windows 上可能需要 **Microsoft Visual C++ Redistributable (x64)**。
若執行時出現 `ImportError: DLL load failed`，到微軟官網下載安裝最新版 VC++ Redistributable 後重試。

### 3-2. PyTorch（GPU）— 已完成

這台筆電有 NVIDIA GPU（RTX 4060 Laptop GPU，驅動 566.14，支援 CUDA 12.7），`modules/emotion.py` 的 `EmotionDetector` 預設 `device=0`（使用 GPU）。

`requirements.txt` 內單純寫 `torch` / `torchvision` 透過一般 `pip install` 預設會抓到 **CPU 版本**，無法使用 GPU。目前已手動安裝 CUDA 12.1 版 torch（`torch-2.5.1+cu121`），並驗證：
```bash
python -c "import torch; print(torch.cuda.is_available(), torch.cuda.get_device_name(0))"
# True NVIDIA GeForce RTX 4060 Laptop GPU
```

**若之後重新建立 `.venv`，需要重複以下步驟**（`pip install -r requirements.txt` 裝的是 CPU 版）：
```bash
pip uninstall -y torch torchvision
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu121
```
> 直接 `pip install torch torchvision --index-url ...` 而不先 `uninstall` 的話，pip 會因為版本需求未鎖定而判定「already satisfied」，不會真的換成 CUDA 版，要特別注意。

> 若 `torch.cuda.is_available()` 是 `False`，`pipeline(..., device=0)` 會直接報錯。此時可暫時把 `EmotionDetector(device=0)` 改成 `device=-1`（CPU）應急。

### 3-3. 第一次執行會自動下載的模型（需要網路）
- `ultralytics` 會自動下載 `yolo11n.pt`（約數十 MB），存放於專案資料夾。
- `transformers` 會自動下載 `trpakov/vit-face-expression`（約 300+ MB），快取於使用者目錄（`~/.cache/huggingface`）。

第一次執行 `python main.py` 時請保持網路連線，並耐心等待下載完成（畫面會顯示「正在載入模型」）。

### 3-4. Windows 相機權限
1. 開啟「設定 → 隱私權與安全性 → 相機」。
2. 確認「允許應用程式存取你的相機」開啟。
3. 確認「允許電腦應用程式存取你的相機」也開啟（桌面 Python 程式屬於此類）。

### 3-5. Windows 通知權限
1. 開啟「設定 → 系統 → 通知」。
2. 確認通知整體是開啟的。
3. `plyer` 在 Windows 上會以 Python（或終端機）名義發出通知，若沒看到通知，檢查「設定 → 系統 → 通知 → 進階」中是否有對應的應用程式被靜音。

## 4. requirements.txt 中尚未串接的套件

- `pystray` 列在原始需求中，但目前 `main.py` 並未實作系統匣圖示（目前是用 `run_background.pyw` + 開機啟動資料夾的方式背景執行，沒有黑視窗也沒有系統匣圖示）。
  - 如果之後想加系統匣圖示（顯示/隱藏 debug 視窗、右鍵結束程式等），需要另外寫 `modules/tray.py` 並在 `main.py` 中用獨立執行緒啟動。
  - `assets/icon.png` 需自行準備一張小圖（建議 32x32 或 64x64 PNG）。

## 5. 開機自動執行設定步驟

1. `Win + R` → 輸入 `shell:startup` → Enter。
2. 在 `Personal_Assistant/` 內對 `run_background.pyw` 按右鍵 → 「建立捷徑」。
3. 把捷徑剪下，貼到剛才開啟的啟動資料夾。
4. 重開機測試是否會自動執行（工作管理員 → 詳細資料 → 應該會看到 `pythonw.exe` 或 `python.exe` 在執行 `main.py`）。

> 注意：`run_background.pyw` 用的是 `sys.executable`，也就是「目前用來執行 .pyw 的那個 Python」。如果用虛擬環境，請確認雙擊 `.pyw` 時系統預設用的是該虛擬環境的 `pythonw.exe`，否則會抓不到已安裝的套件。最保險的做法是在捷徑的「目標」欄位直接指定虛擬環境內的 `pythonw.exe` 路徑，例如：
> ```
> C:\...\Personal_Assistant\.venv\Scripts\pythonw.exe C:\...\Personal_Assistant\run_background.pyw
> ```

## 6. 中文圖表字型

`logger/emotion_log.py` 已設定 matplotlib 使用 `Microsoft JhengHei`（Windows 內建繁體中文字型）顯示圖表標題與座標軸文字。若圖表中文出現方框（缺字），改成系統上實際存在的中文字型名稱即可。

## 7. 測試流程

1. 執行 `python main.py`，觀察 debug 視窗的狀態顯示（`focused` / `distracted` / `absent`、yaw / pitch 數值）。
2. 故意駝背、把臉靠近螢幕，確認姿勢提醒會跳出。
3. 拿瓶子或杯子靠近嘴巴，確認喝水偵測（`drink_detected_now` 觸發、`is_drinking` 持續 1 秒以上才算數）。
4. 觀察情緒辨識結果是否合理（`data/emotion_log.csv` 會逐筆累積）。
5. 按 `C` 鍵測試是否能即時產生 `data/emotion_<日期>.png`。
6. 依實際使用情況回到 `config.py` 微調閾值與時間間隔。

## 8. 疑難排解備忘

| 問題 | 處理方式 |
| --- | --- |
| 提醒太頻繁 | 調整 `modules/notifier.py` 內 `cooldowns` 字典的秒數 |
| 駝背誤報 / 難觸發 | 調整 `config.py` 的 `SLOUCH_SIGNALS_REQUIRED` 與各訊號靈敏度，詳見 [docs/CONFIG.md](./docs/CONFIG.md) 與 [docs/TROUBLESHOOTING.md](./docs/TROUBLESHOOTING.md) |
| 喝水偵測不到 | 看 `[Status]` 的 `hand@mouth` / `obj@mouth`，分別調整 `config.DRINK_HAND_MOUTH_FACTOR` 與 `config.DRINK_YOLO_CONF` |
| GPU 記憶體不夠 / CUDA 報錯 | 暫時把 `modules/emotion.py` 的 `EmotionDetector(device=0)` 改成 `device=-1`，改用 CPU |
| `cv2.imshow` 視窗一直在最上層很煩 | 之後可考慮改用 `cv2.WINDOW_NORMAL` 並移到次要螢幕，或在背景模式下完全不開視窗（移除 `imshow`/`waitKey`） |
| 終端機印出的中文變亂碼（如 `���b...`） | Windows PowerShell 預設文字編碼是 `cp950`（繁體中文），通常在實際的 PowerShell 視窗中會正常顯示；只有在某些工具（如把輸出導到 UTF-8 環境）擷取時才會看到亂碼，不影響程式運作 |
