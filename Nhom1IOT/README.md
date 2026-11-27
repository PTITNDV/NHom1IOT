# ASL Landmark Smart Home

Điều khiển đèn, quạt, cửa mô hình và cảnh báo HELP bằng ký hiệu tay (chữ cái ASL A-Z), nhận diện
qua webcam bằng model do chính project này tự huấn luyện (không dùng model
pretrained của bên thứ ba cho bước phân loại).

## Kiến trúc

```
Webcam --> MediaPipe HandLandmarker (landmark tay) --> Logistic Regression tự train (A-Z) --> Lệnh HTTP --> ESP32 relay
```

- **MediaPipe HandLandmarker**: phát hiện tay, trả về 21 điểm landmark —
  dùng model có sẵn (pretrained) của Google, không tự train lại phần này.
- **Logistic Regression tự train**: nhận 21 điểm landmark làm input (63 chiều:
  x,y,z mỗi điểm), phân loại ra 1 trong 26 chữ cái. Train trên dataset ASL-HG
  (10 người làm ký hiệu). Đây là phần model do project tự huấn luyện.

## Vì sao chọn cách này

- Model là Logistic Regression (một ma trận 63 × 26, file 14 KB), nhận input
  là landmark tay (đã được MediaPipe trích sẵn) thay vì ảnh pixel thô — rất
  nhẹ, không cần GPU, chạy được mỗi khung hình.
- Vì sao không dùng MLP: khi đánh giá leave-one-signer-out (test trên người
  chưa từng có trong dữ liệu train), Logistic Regression đúng 93.8% so với
  91.6% của MLP (63 → 128 → 64 → 26), và khi đoán sai thì ít "tự tin" hơn, nên
  ngưỡng tin cậy 0.6 chặn được khoảng một nửa số lỗi (MLP: khoảng 13%).
  SVM đạt tương đương (94.0%) nhưng file 5.6 MB và cần cài scikit-learn.
- Model được lưu dưới dạng **trọng số numpy thuần (`.npz`)**, không phải
  object scikit-learn pickle — tránh được lỗi tương thích version numpy
  giữa môi trường train (Kaggle) và môi trường chạy thật. `landmark_classifier.py`
  tự tính xác suất (nhân ma trận + softmax) bằng numpy — đã kiểm chứng cho
  kết quả giống hệt `predict_proba` của scikit-learn. File này cũng đọc được
  trọng số MLP (tự nhận dạng loại model từ file .npz).

## Cài đặt & chạy

Yêu cầu: Python 3.9+ (đã test với 3.12), webcam.

```bash
git clone <URL_repo_cua_ban>
cd <ten-repo>
python -m venv .venv
```

Windows (PowerShell):
```powershell
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

macOS/Linux:
```bash
source .venv/bin/activate
pip install -r requirements.txt
```

Chạy (chọn 1):

```bash
python main.py        # cửa sổ OpenCV
```

hoặc

```bash
python web_app.py     # giao diện web, http://localhost:5001
```

Mặc định `config.py` đã bật `USE_WEBCAM = True` và `USE_MOCK_CONTROLLER =
True` — chạy thử ngay được, không cần phần cứng ESP32. Giữ ký hiệu B liên tục
khoảng 1 giây để mở cửa sổ nhận lệnh 1 phút. Trong thời gian đó, giữ ký hiệu
lệnh ổn định 8 khung hình liên tiếp để gửi lệnh. Ký hiệu R tắt HELP bất cứ lúc
nào, kể cả khi cửa sổ nhận lệnh đã đóng.

## Bảng lệnh (chỉnh trong `config.py` → `LETTER_TO_COMMAND`)

| Chữ | Lệnh |
|---|---|
| B | Mở cửa sổ nhận lệnh 1 phút (giữ khoảng 1 giây) |
| L | Bật đèn |
| D | Tắt đèn |
| F | Bật quạt |
| S | Tắt quạt |
| O | Mở khóa cửa |
| C | Khóa cửa |
| H | Bật cảnh báo HELP (tự tắt sau 10 giây) |
| R | Tắt cảnh báo HELP |

17 chữ còn lại vẫn được nhận diện và hiển thị, chỉ không gắn lệnh nào.

## Khi có phần cứng thật (ESP32 điều khiển relay)

Đổi trong `config.py`:
- `USE_MOCK_CONTROLLER = False`
- `ESP32_CONTROL_BASE_URL = "http://<ip-esp32-cua-ban>"`

`device_controller.py` gửi lệnh qua HTTP GET tới ESP32 theo dạng:
- `/light?state=on|off`
- `/fan?state=on|off`
- `/door?state=lock|unlock`

- `/alarm?state=on|off`

Firmware có sẵn tại `esp32_controller/esp32_controller.ino`. Nạp bằng Arduino
IDE sau khi cài board **ESP32 by Espressif Systems** và thư viện **ESP32Servo**,
rồi chọn board **ESP32 Dev Module** (ESP32 DevKit V1). Sửa `WIFI_SSID` và
`WIFI_PASSWORD` trong sketch trước khi nạp. Mở Serial Monitor ở 115200 baud
để xem IP, rồi đặt IP đó vào `ESP32_CONTROL_BASE_URL` và chuyển
`USE_MOCK_CONTROLLER = False` trong `config.py`. Máy chạy Python và ESP32
phải ở cùng mạng Wi-Fi. Truy cập `http://<IP-ESP32>/status` để xem JSON trạng
thái; trang `http://<IP-ESP32>/` cho phép điều khiển thủ công từ trình duyệt.

Kết nối theo tài liệu `Nhom1_IOT_v3.docx`:

| GPIO | Thiết bị |
|---|---|
| 25 | LED đèn qua điện trở 330 Ω, mức HIGH là bật |
| 26 | Relay kênh 1 cho quạt 5 V, active LOW |
| 18 | Servo MG90S cho cửa mô hình |
| 33 | LED cảnh báo HELP, chớp mỗi 250 ms |
| 27 | Relay kênh 2 cho còi active 5 V, active LOW |

Servo cần nguồn 5 V riêng, nối chung GND với ESP32. Không cấp nguồn servo
trực tiếp từ chân 3.3 V của ESP32. Kiểm tra góc `DOOR_LOCK_ANGLE` và
`DOOR_UNLOCK_ANGLE` cho đúng cơ cấu cửa trước khi gắn servo. Trạng thái cửa
trả về là vị trí servo đã ra lệnh, không phải trạng thái từ cảm biến.
Firmware chỉ nên dùng trong mạng nội bộ tin cậy vì các endpoint không có xác thực.

## Cấu trúc project

```
config.py              # cấu hình camera/thiết bị/ngưỡng tin cậy/mapping lệnh
device_controller.py   # gửi lệnh HTTP tới ESP32, hoặc giả lập (mock)
landmark_classifier.py # load trọng số .npz, tự tính xác suất bằng numpy
recognizer.py           # vòng lặp xử lý từng khung hình, debounce, gửi lệnh
main.py                 # chạy bằng cửa sổ OpenCV
web_app.py               # chạy bằng giao diện web (Flask, cổng 5001)
esp32_controller/
  esp32_controller.ino    # firmware ESP32 DevKit V1
models/
  asl_landmark_logreg_weights.npz  # trọng số Logistic Regression đã train
  hand_landmarker.task           # model MediaPipe HandLandmarker
requirements.txt
```
