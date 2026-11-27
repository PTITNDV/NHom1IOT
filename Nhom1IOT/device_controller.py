"""Gửi lệnh HTTP tới ESP32 thật hoặc dùng bộ điều khiển giả lập để thử khi chưa có mạch."""

import requests
import time

COMMAND_TO_REQUEST = {
    "arm_beep": ("/beep", {}),
    "light_on": ("/light", {"state": "on"}),
    "light_off": ("/light", {"state": "off"}),
    "fan_on": ("/fan", {"state": "on"}),
    "fan_off": ("/fan", {"state": "off"}),
    "door_unlock": ("/door", {"state": "unlock"}),
    "door_lock": ("/door", {"state": "lock"}),
    "alarm_on": ("/alarm", {"state": "on"}),
    "alarm_off": ("/alarm", {"state": "off"}),
}

# Ánh xạ tên lệnh sang thiết bị và giá trị mới để cập nhật trạng thái cục bộ hoặc giả lập.
COMMAND_TO_STATE = {
    "light_on": ("light", "on"),
    "light_off": ("light", "off"),
    "fan_on": ("fan", "on"),
    "fan_off": ("fan", "off"),
    "door_unlock": ("door", "unlocked"),
    "door_lock": ("door", "locked"),
    "alarm_on": ("alarm", "on"),
    "alarm_off": ("alarm", "off"),
}


class DeviceController:
    """Gửi yêu cầu HTTP thật tới ESP32 điều khiển relay."""

    def __init__(self, base_url, timeout_seconds=2.0):
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.state = {"light": "off", "fan": "off", "door": "locked", "alarm": "off"}
        self.alarm_deadline = None

    def send_command(self, command_name):
        if command_name not in COMMAND_TO_REQUEST:
            return False
        path, params = COMMAND_TO_REQUEST[command_name]
        try:
            response = requests.get(
                f"{self.base_url}{path}", params=params, timeout=self.timeout_seconds
            )
            response.raise_for_status()
            if command_name == "arm_beep":
                return True
            device_key, value = COMMAND_TO_STATE[command_name]
            self.state[device_key] = value
            if device_key == "alarm":
                self.alarm_deadline = time.monotonic() + 10 if value == "on" else None
            return True
        except requests.RequestException as exc:
            print(f"[device_controller] Failed to send '{command_name}': {exc}")
            return False

    def get_state(self):
        if self.alarm_deadline is not None and time.monotonic() >= self.alarm_deadline:
            self.state["alarm"] = "off"
            self.alarm_deadline = None
        return self.state


class MockDeviceController:
    """Giả lập bộ điều khiển bằng trạng thái cục bộ, không gọi mạng."""

    def __init__(self):
        self.state = {"light": "off", "fan": "off", "door": "locked", "alarm": "off"}
        self.alarm_deadline = None

    def send_command(self, command_name):
        if command_name == "arm_beep":
            print("[MOCK] Command window opened: beep")
            return True
        if command_name not in COMMAND_TO_STATE:
            return False
        device_key, value = COMMAND_TO_STATE[command_name]
        self.state[device_key] = value
        if device_key == "alarm":
            self.alarm_deadline = time.monotonic() + 10 if value == "on" else None
        print(f"[MOCK] {device_key} -> {value}")
        return True

    def get_state(self):
        if self.alarm_deadline is not None and time.monotonic() >= self.alarm_deadline:
            self.state["alarm"] = "off"
            self.alarm_deadline = None
        return self.state
