# 設定與調校 (`config.py`)

所有可調整的閾值都集中在 `config.py`。程式執行時，終端機每隔 `STATUS_PRINT_INTERVAL` 秒會輸出一次目前所有偵測結果（專注狀態、姿勢數值、情緒分數、喝水狀態），debug 視窗也會即時顯示主要數值——**調整任何閾值前，建議先看這些即時數值，取「正常」與「該觸發」之間的中間值**。

## 功能開關

| 設定項 | 說明 | 預設值 |
| --- | --- | --- |
| `ENABLE_FOCUS` / `ENABLE_SLOUCH` / `ENABLE_TOO_CLOSE` / `ENABLE_EMOTION` / `ENABLE_DRINK` | 各功能開關，想單獨測試某功能時把其他設為 `False`（關閉的功能不會載入模型，啟動更快） | 全部 `True` |

## 鏡頭

| 設定項 | 說明 | 預設值 |
| --- | --- | --- |
| `CAMERA_INDEX` | 鏡頭編號，通常筆電是 0 | `0` |
| `FRAME_WIDTH` / `FRAME_HEIGHT` / `FPS` | 擷取解析度與張數 | `640` / `480` / `30` |

## 專注 / 發呆偵測

| 設定項 | 說明 | 預設值 |
| --- | --- | --- |
| `FOCUS_ABSENCE_THRESHOLD` | 偵測不到臉超過幾秒視為離開 | `10` 秒 |
| `DISTRACTION_THRESHOLD` | 視線偏移超過幾秒提醒專注 | `15` 秒 |
| `GAZE_YAW_THRESHOLD` | 左右偏轉容忍角度 | `30` 度 |
| `GAZE_PITCH_UP_THRESHOLD` / `GAZE_PITCH_DOWN_THRESHOLD` | 抬頭 / 低頭容忍角度（低頭看手機角度通常較小，故設較靈敏） | `25` / `15` 度 |
| `EYE_CLOSED_RATIO` | 眼睛開合度低於此值視為閉眼（終端機 `ear`：睜眼約 0.3、閉眼約 0.1） | `0.18` |
| `EYE_GAZE_OFFSET` | 虹膜偏離眼眶中央超過此比例視為眼睛看旁邊（`gaze` 0.5＝正中） | `0.10` |

> 若實測發現低頭時 `pitch` 是正值（與假設相反），將 `GAZE_PITCH_UP_THRESHOLD` 與 `GAZE_PITCH_DOWN_THRESHOLD` 對調即可。

## 姿勢偵測（駝背 / 太近）

駝背採「啟動先校正基準坐姿，之後比對多訊號」的方式。判定條件有兩種：**達到訊號數門檻並持續一段時間**，或**任一訊號持續過久**。

| 設定項 | 說明 | 預設值 |
| --- | --- | --- |
| `SLOUCH_CALIBRATION_SECONDS` | 啟動後校正基準坐姿的秒數（這段時間請坐正） | `5` 秒 |
| `SLOUCH_SIGNALS_REQUIRED` | 至少同時成立幾個訊號才判定駝背（設 `1` 較易觸發、`3` 最嚴格） | `2` |
| `SLOUCH_DIFF_RATIO` | 訊號1：耳肩高度差縮小到基準的幾成以下（頭前傾） | `0.85` |
| `SLOUCH_NOSE_DROP` | 訊號2：鼻子比基準下降超過畫面高度的幾成（身體垮下去） | `0.04` |
| `SLOUCH_FACE_GROW` | 訊號3：臉比基準大幾倍以上（身體前傾靠近螢幕） | `1.15` |
| `SLOUCH_SIDE_LEAN` / `SLOUCH_HEAD_TILT` / `SLOUCH_SHOULDER_TILT` / `SLOUCH_BODY_SHIFT` | 訊號4 的四種側傾指標（頭偏移 / 歪頭 / 肩線傾斜 / 整個人平移，任一成立即算），皆以肩寬為比例尺 | `0.20` / `0.18` / `0.10` / `0.25` |
| `SLOUCH_DURATION_THRESHOLD` | 達到訊號數門檻後持續幾秒才提醒 | `10` 秒 |
| `SLOUCH_SINGLE_SIGNAL_DURATION` | 任一訊號持續超過幾秒也提醒（輕微但長時間的不良姿勢） | `60` 秒 |
| `FACE_SIZE_TOO_CLOSE` | 臉部佔畫面比例超過此值視為太近，數值越小越容易觸發 | `0.32` |
| `TOO_CLOSE_DURATION_THRESHOLD` | 持續太近超過幾秒才提醒 | `3` 秒 |

> 駝背基準是跟「啟動時坐姿」比的，中途若移動椅子位置，重啟程式重新校正最準。

## 喝水提醒

喝水動作以「手舉到嘴邊停留一段時間後放下、且停留期間嘴邊有偵測到物體（不限類別）」判定，可避免空手摸臉誤判、也能偵測 YOLO 認不出類別的水壺。

| 設定項 | 說明 | 預設值 |
| --- | --- | --- |
| `DRINK_REMINDER_INTERVAL` | 喝水提醒間隔（分鐘） | `15` |
| `DRINK_DETECTION_ENABLED` | 是否啟用喝水動作偵測（偵測到則重置計時器） | `True` |
| `DRINK_YOLO_CONF` | YOLO 物體偵測信心值門檻。判斷只需「嘴邊有任何物體」，故設較低讓認不出類別的水壺也能被抓到 | `0.15` |
| `DRINK_CONFIRM_SECONDS` / `DRINK_MAX_HOLD_SECONDS` | 手在嘴邊停留多久才算喝水（下限避免揮手經過、上限避免托下巴/休息） | `0.5` / `15` 秒 |
| `DRINK_HAND_MOUTH_FACTOR` | 手到嘴的距離倍率，調大更容易判定「手舉到嘴邊」 | `2.0` |

## 情緒記錄

針對預訓練 FER 模型的弱點做了多項修正：先裁切臉部再辨識、以類別權重補償模型偏差、嘟嘴幾何特徵加權，並以時段平均分佈（而非單一瞬間結果）記錄。

| 設定項 | 說明 | 預設值 |
| --- | --- | --- |
| `EMOTION_LOG_INTERVAL` | 情緒記錄間隔（分鐘），記錄該時段平均分佈 | `5` |
| `EMOTION_LABELS` | 模型輸出的七種情緒標籤 | angry, disgust, fear, happy, neutral, sad, surprise |
| `EMOTION_CLASS_WEIGHTS` | 各類別分數權重（補償 sad/angry 不敏感、happy 過敏、fear↔surprise 混淆） | sad `1.3` / angry `1.8` / happy `0.8` / fear `0.5` |
| `EMOTION_POUT_THRESHOLD` / `EMOTION_POUT_BOOST` | 偵測到嘟嘴/嘴角下垂（`pout`）時，額外加倍 sad/angry 的門檻與倍率 | `0.08` / `2.0` |

## 通知 / 番茄鐘 / 除錯

| 設定項 | 說明 | 預設值 |
| --- | --- | --- |
| `NOTIFICATION_TITLE` | 通知標頭（同時設為 AppUserModelID，避免顯示成「Python」） | `個人助理` |
| `NOTIFICATION_TIMEOUT` | 通知顯示時間 | `5` 秒 |
| `FOCUS_SESSION_MINUTES` / `BREAK_MINUTES` | 番茄鐘專注 / 休息時間（分鐘） | `25` / `5` |
| `STATUS_PRINT_INTERVAL` | 終端機輸出偵測狀態的間隔 | `3` 秒 |

各通知類型的冷卻時間定義在 `modules/notifier.py` 的 `cooldowns`；其中 `too_close` 設為與通知顯示時間一致（幾乎不冷卻），讓「持續太近」時能連續提醒。
