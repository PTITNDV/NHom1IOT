"""Xử lý từng khung hình: phát hiện bàn tay, phân loại điểm mốc,
xác nhận dự đoán ổn định và gửi lệnh. Dùng chung cho main.py và web_app.py.

Dùng mediapipe.tasks.vision.HandLandmarker giống bước trích xuất dữ liệu huấn luyện
trong ../training/asl_landmark/train_on_kaggle.py. API mp.solutions.hands cũ
tạo tọa độ khác đôi chút và đã làm giảm độ chính xác trong thử nghiệm."""

import time

import cv2
import mediapipe as mp

import config
import landmark_classifier
from device_controller import DeviceController, MockDeviceController

BaseOptions = mp.tasks.BaseOptions
HandLandmarker = mp.tasks.vision.HandLandmarker
HandLandmarkerOptions = mp.tasks.vision.HandLandmarkerOptions
VisionRunningMode = mp.tasks.vision.RunningMode
HAND_CONNECTIONS = mp.tasks.vision.HandLandmarksConnections.HAND_CONNECTIONS


def build_controller():
    if config.USE_MOCK_CONTROLLER:
        print("Using MOCK device controller (no ESP32 relay board yet).")
        return MockDeviceController()
    return DeviceController(config.ESP32_CONTROL_BASE_URL)


def draw_landmarks(frame, hand_landmarks):
    height, width = frame.shape[:2]
    points = [(int(lm.x * width), int(lm.y * height)) for lm in hand_landmarks]
    for conn in HAND_CONNECTIONS:
        cv2.line(frame, points[conn.start], points[conn.end], (0, 255, 0), 2)
    for point in points:
        cv2.circle(frame, point, 3, (0, 0, 255), -1)


class SignRecognizer:
    def __init__(self):
        self.controller = build_controller()
        print(f"Using ASL landmark recognizer ('{config.LANDMARK_MODEL_PATH}').")

        options = HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=config.HAND_LANDMARKER_MODEL_PATH),
            running_mode=VisionRunningMode.IMAGE,
            num_hands=1,
            min_hand_detection_confidence=0.5,
        )
        self.landmarker = HandLandmarker.create_from_options(options)

        self.stable_command = None
        self.stable_count = 0
        self.last_sent_time = {}
        self.b_hold_started_at = None
        self.b_activated = False
        self.command_window_until = 0.0
        self.last_overlay_text = "No hand detected"

    def _recognize_letter(self, hand_landmarks, handedness_label):
        letter, confidence = landmark_classifier.classify(
            hand_landmarks, handedness_label, config.LANDMARK_MODEL_PATH
        )
        if confidence < config.LANDMARK_CONFIDENCE_THRESHOLD:
            return None, None, f"Letter: {letter}? ({confidence:.2f}, low confidence)"

        command = config.LETTER_TO_COMMAND.get(letter)
        return letter, command, f"Letter: {letter} ({confidence:.2f})  Command: {command}"

    def _handle_letter(self, letter, command, now):
        """Giữ B liên tục để mở nhận lệnh; chỉ gửi lệnh thiết bị khi cửa sổ đang mở."""
        if letter == "B":
            if self.b_hold_started_at is None:
                self.b_hold_started_at = now
            elif not self.b_activated and now - self.b_hold_started_at >= config.COMMAND_ARM_HOLD_SECONDS:
                self.command_window_until = now + config.COMMAND_WINDOW_SECONDS
                self.b_activated = True
                self.controller.send_command("arm_beep")
                print("Command window opened by B")
        else:
            self.b_hold_started_at = None
            self.b_activated = False

        allowed_command = command if (command == "alarm_off" or now < self.command_window_until) else None
        if allowed_command == self.stable_command and allowed_command is not None:
            self.stable_count += 1
        else:
            self.stable_command = allowed_command
            self.stable_count = 1

        if allowed_command is not None and self.stable_count == config.LANDMARK_STABLE_FRAMES:
            last_time = self.last_sent_time.get(allowed_command, float("-inf"))
            if now - last_time >= config.COMMAND_COOLDOWN_SECONDS:
                if self.controller.send_command(allowed_command):
                    print(f"Sent command: {allowed_command}")
                    self.last_sent_time[allowed_command] = now

    def process(self, frame):
        """Nhận ảnh BGR, vẽ điểm mốc và chữ lên ảnh; gửi lệnh khi ký hiệu được xác nhận."""
        frame = cv2.flip(frame, 1)
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
        result = self.landmarker.detect(mp_image)

        hand_present = bool(result.hand_landmarks and result.handedness)
        current_letter = None
        current_command = None

        if hand_present:
            hand_landmarks = result.hand_landmarks[0]
            handedness_label = result.handedness[0][0].category_name
            draw_landmarks(frame, hand_landmarks)
            current_letter, current_command, self.last_overlay_text = self._recognize_letter(
                hand_landmarks, handedness_label
            )
        else:
            self.last_overlay_text = "No hand detected"

        now = time.monotonic()
        self._handle_letter(current_letter, current_command, now)

        cv2.putText(
            frame, self.last_overlay_text, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2
        )
        remaining = max(0.0, self.command_window_until - now)
        window_text = f"Commands active: {remaining:.1f}s" if remaining else "Hold B for 1s to enable commands"
        cv2.putText(
            frame, window_text, (10, 90), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 200, 0), 2
        )
        state = self.controller.get_state()
        state_text = (
            f"Light: {state['light']}  Fan: {state['fan']}  "
            f"Door: {state['door']}  HELP: {state['alarm']}"
        )
        cv2.putText(
            frame, state_text, (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 200, 255), 2
        )
        return frame

    def close(self):
        self.landmarker.close()
