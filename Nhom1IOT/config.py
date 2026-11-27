# Đặt True để dùng webcam tích hợp hoặc webcam USB của laptop thay cho ESP32-CAM.
USE_WEBCAM = True
WEBCAM_INDEX = 0

# Địa chỉ luồng video ESP32-CAM; chỉ dùng khi USE_WEBCAM là False.
ESP32_CAM_STREAM_URL = "http://192.168.110.100"

# Đặt True để giả lập thiết bị bằng trạng thái trên máy tính.
# Đặt False để gửi lệnh HTTP đến ESP32 thật.
USE_MOCK_CONTROLLER = False

# Địa chỉ ESP32 điều khiển đèn, quạt và cửa.
# Chỉ dùng khi USE_MOCK_CONTROLLER là False.
ESP32_CONTROL_BASE_URL = "http://192.168.110.51"

# Đường dẫn trọng số đã huấn luyện trên ASL-HG trong ../training/asl_landmark/experiments/.
# Trọng số lưu bằng mảng numpy (.npz), không dùng đối tượng scikit-learn dạng pickle.
# Mô hình triển khai là hồi quy logistic đa lớp (63 đầu vào, 26 đầu ra).
# Đánh giá trên người chưa có trong tập huấn luyện đạt 93,8%, so với MLP là 91,6%.
# Mô hình ít tự tin quá mức khi sai nên ngưỡng bên dưới loại được nhiều lỗi hơn.
# landmark_classifier.py cũng tự nhận dạng trọng số MLP từ tệp .npz.
# Có thể đổi đường dẫn qua biến môi trường ASL_MODEL_PATH mà không sửa mã.
import os
LANDMARK_MODEL_PATH = os.environ.get("ASL_MODEL_PATH", "models/asl_landmark_logreg_weights.npz")

# Đường dẫn mô hình MediaPipe HandLandmarker. Phải dùng cùng API như khi huấn luyện:
# mediapipe.tasks.vision.HandLandmarker, không dùng mp.solutions.hands cũ.
# Hai API tạo tọa độ hơi khác nhau; dùng sai API có thể giảm độ chính xác.
# Thử nghiệm trước đó: solutions.hands sai 2/3 mẫu, HandLandmarker đúng 3/3 mẫu.
HAND_LANDMARKER_MODEL_PATH = "models/hand_landmarker.task"

# Bỏ dự đoán có độ tin cậy thấp hơn ngưỡng này. Trên ảnh ASL-HG của người chưa thấy,
# ngưỡng loại khoảng nửa số lỗi và khoảng 4% dự đoán đúng.
# Ảnh webcam có thể khác dữ liệu đánh giá nên đây không phải bảo đảm độ chính xác.
LANDMARK_CONFIDENCE_THRESHOLD = 0.6

# Mô hình tuyến tính trên 63 giá trị chạy ở từng khung hình.
# Chỉ gửi lệnh khi đủ số khung hình liên tiếp đồng ý, tránh kích hoạt do tay lướt qua.
LANDMARK_STABLE_FRAMES = 8

# Khoảng cách tối thiểu giữa hai lần gửi cùng một lệnh,
# tránh relay đóng ngắt liên tục khi dự đoán dao động quanh ngưỡng tin cậy.
COMMAND_COOLDOWN_SECONDS = 1.5

# Giữ B liên tục để mở nhận lệnh trong thời gian giới hạn.
# R vẫn tắt được HELP kể cả khi cửa sổ nhận lệnh đã đóng.
COMMAND_ARM_HOLD_SECONDS = 1.0
COMMAND_WINDOW_SECONDS = 10.0

# Ánh xạ chữ cái ASL sang lệnh; sửa bảng này để đổi ký hiệu điều khiển.
LETTER_TO_COMMAND = {
    "L": "light_on",     # Bật đèn
    "D": "light_off",    # Tắt đèn
    "F": "fan_on",       # Bật quạt
    "S": "fan_off",      # Tắt quạt
    "O": "door_unlock",  # Mở cửa
    "C": "door_lock",    # Đóng cửa
    "H": "alarm_on",     # Bật HELP
    "R": "alarm_off",    # Tắt cảnh báo HELP
}
