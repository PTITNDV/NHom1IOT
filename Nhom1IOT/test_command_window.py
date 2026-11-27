"""Kiểm thử thời gian mở nhận lệnh cử chỉ, không cần webcam."""

import unittest
import sys
from types import SimpleNamespace
from unittest.mock import Mock

# Chỉ kiểm tra thời gian nhận lệnh; nhập recognizer không cần môi trường camera thật.
try:
    import mediapipe
except ModuleNotFoundError:
    sys.modules["mediapipe"] = SimpleNamespace(
        tasks=SimpleNamespace(
            BaseOptions=object,
            vision=SimpleNamespace(
                HandLandmarker=object,
                HandLandmarkerOptions=object,
                RunningMode=object,
                HandLandmarksConnections=SimpleNamespace(HAND_CONNECTIONS=[]),
            ),
        )
    )

import recognizer


class CommandWindowTests(unittest.TestCase):
    def setUp(self):
        self.recognizer = recognizer.SignRecognizer.__new__(recognizer.SignRecognizer)
        self.recognizer.controller = Mock()
        self.recognizer.controller.send_command.return_value = True
        self.recognizer.b_hold_started_at = None
        self.recognizer.b_activated = False
        self.recognizer.command_window_until = 0.0
        self.recognizer.stable_command = None
        self.recognizer.stable_count = 0
        self.recognizer.last_sent_time = {}

    def show(self, letter, command, start, frames=8):
        for i in range(frames):
            self.recognizer._handle_letter(letter, command, start + i * 0.01)

    def test_b_must_be_held_for_one_second_before_commands_work(self):
        self.show("L", "light_on", 10)
        self.recognizer.controller.send_command.assert_not_called()

        self.recognizer._handle_letter("B", None, 20)
        self.recognizer._handle_letter("B", None, 20.99)
        self.assertEqual(self.recognizer.command_window_until, 0.0)
        self.recognizer._handle_letter("B", None, 21.0)
        self.assertEqual(self.recognizer.command_window_until, 31.0)
        self.recognizer.controller.send_command.assert_called_once_with("arm_beep")
        self.recognizer.controller.send_command.reset_mock()

        self.show("L", "light_on", 21.1)
        self.recognizer.controller.send_command.assert_called_once_with("light_on")

    def test_window_expires_and_r_can_stop_help_outside_window(self):
        self.recognizer.command_window_until = 81.0
        self.show("H", "alarm_on", 81.0)
        self.recognizer.controller.send_command.assert_not_called()

        self.show("R", "alarm_off", 83.0)
        self.recognizer.controller.send_command.assert_called_once_with("alarm_off")

    def test_o_and_c_send_door_commands_inside_window(self):
        self.recognizer.command_window_until = 90.0
        self.show("O", "door_unlock", 20.0)
        self.show("C", "door_lock", 21.0)
        self.assertEqual(
            [call.args[0] for call in self.recognizer.controller.send_command.call_args_list],
            ["door_unlock", "door_lock"],
        )

    def test_b_must_be_released_before_it_can_rearm(self):
        self.recognizer._handle_letter("B", None, 20.0)
        self.recognizer._handle_letter("B", None, 21.0)
        self.recognizer._handle_letter("B", None, 82.0)
        self.assertEqual(self.recognizer.command_window_until, 31.0)
        self.recognizer.controller.send_command.assert_called_once_with("arm_beep")
        self.recognizer._handle_letter(None, None, 82.1)
        self.recognizer._handle_letter("B", None, 83.0)
        self.recognizer._handle_letter("B", None, 84.0)
        self.assertEqual(self.recognizer.command_window_until, 94.0)
        self.assertEqual(self.recognizer.controller.send_command.call_count, 2)


if __name__ == "__main__":
    unittest.main()
