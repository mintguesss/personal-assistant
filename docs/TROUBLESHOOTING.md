# 常見問題

調整任何閾值前，建議先看終端機每隔幾秒輸出的 `[Status]` 即時數值，以及 debug 視窗上的數字，據此微調。各設定項說明見 [CONFIG.md](./CONFIG.md)。

## 通知相關

- **提醒太頻繁** → 增加 `modules/notifier.py` 中對應通知類型的 `cooldowns` 時間。
- **通知標頭顯示成「Python」** → 已透過設定 AppUserModelID 修正；若仍出現，確認 `NOTIFICATION_TITLE` 有正確設定且系統支援。

## 姿勢偵測

- **駝背難以觸發** → 將 `SLOUCH_SIGNALS_REQUIRED` 改為 `1`，或調整四個訊號的靈敏度：
  - 訊號 1~3：`SLOUCH_DIFF_RATIO` 調高、`SLOUCH_NOSE_DROP` 調低、`SLOUCH_FACE_GROW` 調低
  - 訊號 4（側傾）：`SLOUCH_SIDE_LEAN` / `SLOUCH_HEAD_TILT` / `SLOUCH_SHOULDER_TILT` / `SLOUCH_BODY_SHIFT` 調低
- **駝背誤報太多** → 上述反向調整。
- **注意**：啟動後前幾秒要坐正，基準才會準；中途移動椅子位置請重啟程式重新校正。

## 太靠近螢幕

- **提醒時機不對** → 持續太近 `TOO_CLOSE_DURATION_THRESHOLD` 秒後才觸發；要更靈敏可調低 `FACE_SIZE_TOO_CLOSE`。
- **只要太近就一直跳通知** → 這是設計行為（每則通知顯示完立刻跳下一則）。覺得太吵可在 `modules/notifier.py` 的 `cooldowns["too_close"]` 加大冷卻時間。
- **貼很近反而不觸發** → 臉貼太近時臉部偵測會失效，程式已改用肩寬/耳距估算備援；若仍無效，看 `[Status]` 的 `face_ratio` 來源 `src` 是否為 `none`。

## 喝水偵測

判斷方式：手舉到嘴邊（`hand@mouth`）停留 `DRINK_CONFIRM_SECONDS`～`DRINK_MAX_HOLD_SECONDS` 秒、且停留期間嘴邊有偵測到物體（`obj@mouth`，不限類別），**放下的瞬間**才算喝了一次水。空手舉到嘴邊（沒有物體）或手放著超過上限（托下巴/休息）都不算。

- **完全偵測不到** → 看 `[Status]`：
  - `hand@mouth` 沒亮 → 調大 `DRINK_HAND_MOUTH_FACTOR`
  - `obj@mouth` 一直是空的 → 調低 `DRINK_YOLO_CONF`
- **喝完放下卻沒反應** → 確認停留時間落在 `DRINK_CONFIRM_SECONDS`～`DRINK_MAX_HOLD_SECONDS` 之間；習慣慢慢喝可調大上限。

## 情緒辨識

- **辨識不準** → 已先裁切臉部區域再辨識，並用 `EMOTION_CLASS_WEIGHTS` 補償模型偏差（sad/angry 加權、happy 降權、fear 降權避免與 surprise 混淆），偵測到嘟嘴（`pout`）時加倍 sad/angry。可參考終端機的前三名分數與 `pout` 值微調這些設定。
- **說明**：`trpakov/vit-face-expression` 模型本身對微表情的辨識有限，且記錄為時段平均分佈，結果僅供參考。

## 鏡頭

- **無法開啟鏡頭** → 確認 `config.py` 的 `CAMERA_INDEX` 是否正確，以及 Windows 相機隱私權限是否允許桌面應用程式存取。

---

更多系統環境設定與手動安裝步驟，請參考 [SETUP_NOTES.md](../SETUP_NOTES.md)。
