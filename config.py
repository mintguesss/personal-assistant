# config.py

# 鏡頭設定
CAMERA_INDEX = 0          # 鏡頭編號，通常筆電是0
FRAME_WIDTH = 640
FRAME_HEIGHT = 480
FPS = 30

# 功能開關（測試用：想單獨測某個功能，把其他的設為 False）
ENABLE_FOCUS = True        # 專注/發呆偵測 + 番茄鐘
ENABLE_SLOUCH = True       # 駝背偵測
ENABLE_TOO_CLOSE = True    # 太靠近螢幕偵測
ENABLE_EMOTION = True      # 情緒辨識
ENABLE_DRINK = True        # 喝水偵測 + 喝水提醒

# 專注偵測設定
# 臉部消失超過此秒數視為離開
FOCUS_ABSENCE_THRESHOLD = 10      # 秒，偵測不到臉超過10秒 → 可能離開
DISTRACTION_THRESHOLD = 15        # 秒，視線偏移超過15秒 → 提醒專注
# 頭部姿態容忍角度（單位：度），超過視為看別處
GAZE_YAW_THRESHOLD = 30           # 左右偏轉超過30度視為看別處
GAZE_PITCH_UP_THRESHOLD = 25     # 抬頭超過25度視為看別處
GAZE_PITCH_DOWN_THRESHOLD = 15   # 低頭超過15度視為看別處（低頭看手機角度通常不大，設較靈敏；若發現方向相反請與上面對調）
# 眼睛偵測
EYE_CLOSED_RATIO = 0.18           # 眼睛開合度低於此值視為閉眼（看終端機 ear 數值：睜眼約0.3，閉眼約0.1）
EYE_GAZE_OFFSET = 0.10            # 虹膜偏離眼眶中央超過此比例視為眼睛看旁邊（gaze 0.5=正中，>0.6或<0.4就算沒在看）

# 姿勢偵測設定
# 駝背判斷：啟動後先收集幾秒「正常坐姿」當基準，之後用多重訊號綜合判斷
SLOUCH_CALIBRATION_SECONDS = 5    # 秒，啟動後校正基準姿勢的時間（這段時間請坐正）
SLOUCH_DIFF_RATIO = 0.85          # 訊號1：耳肩高度差縮小到基準的85%以下（頭前傾）
SLOUCH_NOSE_DROP = 0.04           # 訊號2：鼻子比基準下降超過畫面高度的4%（身體垮下去）
SLOUCH_FACE_GROW = 1.15           # 訊號3：臉比基準大1.15倍以上（身體前傾靠近螢幕）
SLOUCH_SIDE_LEAN = 0.20           # 訊號4：頭部偏離肩膀中心超過肩寬的20%（左右歪坐）
SLOUCH_HEAD_TILT = 0.18           # 訊號4：頭部側傾（耳朵高度差）超過肩寬的18%（歪頭）
SLOUCH_SHOULDER_TILT = 0.10       # 訊號4：肩膀線傾斜（左右肩高度差）超過肩寬的10%（身體歪但頭沒動）
SLOUCH_BODY_SHIFT = 0.25          # 訊號4：身體中心偏離校正位置超過肩寬的25%（整個人平移過去，肩平頭正但脊椎彎）
SLOUCH_SIGNALS_REQUIRED = 2       # 至少同時成立幾個訊號才算駝背
SLOUCH_DURATION_THRESHOLD = 10    # 秒，駝背持續超過此秒數才提醒（避免誤報）
SLOUCH_SINGLE_SIGNAL_DURATION = 60  # 秒，「任一」訊號持續超過此秒數也提醒（輕微但長時間的不良姿勢）
# 頭部距離螢幕：使用臉部大小估算（臉越大代表越近）
FACE_SIZE_TOO_CLOSE = 0.32        # 臉部寬度佔畫面寬度比例超過此值視為太近（看終端機印的 face_ratio 數值來微調：取「正常坐姿」與「太近」之間的值）
TOO_CLOSE_DURATION_THRESHOLD = 3  # 秒，持續太近超過此秒數才提醒

# 喝水提醒設定
DRINK_REMINDER_INTERVAL = 15      # 分鐘，每15分鐘提醒喝水
# 喝水動作偵測：偵測到喝水動作則重置計時器
DRINK_DETECTION_ENABLED = True
DRINK_YOLO_CONF = 0.15            # YOLO 偵測物體的信心值門檻。判斷只需「嘴邊有任何物體」不限類別，所以設低一點，讓認不出類別的水壺也能被抓到
DRINK_CONFIRM_SECONDS = 0.5       # 秒，手在嘴邊至少停留此秒數才可能算喝水（避免揮手經過誤判）
DRINK_MAX_HOLD_SECONDS = 15       # 秒，手在嘴邊超過此秒數視為托下巴/休息，不算喝水
DRINK_HAND_MOUTH_FACTOR = 2.0     # 手到嘴的距離 < 耳距 x 此倍數 → 視為手舉到嘴邊，調大更容易觸發

# 情緒記錄設定
EMOTION_LOG_INTERVAL = 5          # 分鐘，每5分鐘記錄一次情緒
EMOTION_LABELS = ['angry', 'disgust', 'fear', 'happy', 'neutral', 'sad', 'surprise']
# 各類別分數權重：模型對 sad/angry 較不敏感，乘上倍率讓它們更容易被選為結果。
# 調太高會誤判（例如面無表情被判成 sad），看終端機的前三名分數來微調
EMOTION_CLASS_WEIGHTS = {
    "sad": 1.3,
    "angry": 1.8,
    "happy": 0.8,   # happy 容易過度觸發，降權
    "fear": 0.5,    # 模型的 fear 常和 surprise 混淆，降權讓 surprise 至少有兩倍優勢
}
# 嘟嘴/嘴角下垂偵測：嘴角明顯低於嘴唇中線時，加倍 sad/angry 的分數
EMOTION_POUT_THRESHOLD = 0.08     # 嘴角下垂程度門檻（看終端機 pout 數值：正常約0上下，嘟嘴/癟嘴時會變大）
EMOTION_POUT_BOOST = 2.0          # 嘟嘴時 sad/angry 分數的額外倍率

# 通知設定
NOTIFICATION_TITLE = "個人助理"
NOTIFICATION_TIMEOUT = 5          # 秒，通知顯示時間

# 除錯設定
STATUS_PRINT_INTERVAL = 3         # 秒，每隔幾秒在終端機輸出一次目前偵測狀態

# 休息提醒
FOCUS_SESSION_MINUTES = 25        # 分鐘，專注25分鐘後提醒休息（番茄鐘概念）
BREAK_MINUTES = 5                 # 休息5分鐘
