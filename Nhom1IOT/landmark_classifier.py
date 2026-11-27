"""Phân loại chữ ASL từ điểm mốc MediaPipe, huấn luyện trên ASL-HG.
Xem ../training/asl_landmark/experiments/.

Đọc trọng số .npz và tính suy luận trực tiếp bằng numpy để tránh phụ thuộc
phiên bản numpy/scikit-learn của đối tượng pickle và không cần cài scikit-learn.
Việc nạp pickle khác phiên bản từng gây lỗi MT19937 is not a known BitGenerator.

Tự nhận dạng hai loại mô hình từ các mảng trọng số:
- MLP (W0,b0,W1,b1,W2,b2): relu, relu, softmax.
- Hồi quy logistic (W,b): softmax(x W + b).
Cả hai đã được đối chiếu với predict_proba, sai lệch tuyệt đối tối đa khoảng 1e-7."""

import numpy as np

_cache = {}

CANONICAL_HANDEDNESS = "Right"


def _load_weights(weights_path):
    if weights_path not in _cache:
        print(f"Loading landmark classifier weights from '{weights_path}'...")
        data = np.load(weights_path, allow_pickle=True)
        if "W0" in data:
            kind = "mlp"
            weights = {k: data[k] for k in ("W0", "b0", "W1", "b1", "W2", "b2")}
        elif "W" in data:
            kind = "logreg"
            weights = {"W": data["W"], "b": data["b"]}
        else:
            raise ValueError(f"Unknown weights format in {weights_path}: {list(data.keys())}")
        print(f"  model kind: {kind}")
        _cache[weights_path] = (kind, weights, data["classes"])
    return _cache[weights_path]


def normalize_landmarks(landmarks, handedness_label):
    """landmarks gồm 21 điểm MediaPipe có thuộc tính x, y, z.
Phải giống tiền xử lý huấn luyện trong ../training/asl_landmark/experiments/loso_on_kaggle.py:
lật tay trái sang hướng tay phải, đưa cổ tay về gốc tọa độ,
chuẩn hóa theo khoảng cách từ cổ tay đến khớp gốc ngón giữa."""
    pts = np.array([[lm.x, lm.y, lm.z] for lm in landmarks], dtype=np.float32)
    if handedness_label != CANONICAL_HANDEDNESS:
        pts[:, 0] = -pts[:, 0]
    pts -= pts[0]
    scale_ref = np.linalg.norm(pts[9])
    if scale_ref < 1e-6:
        scale_ref = 1.0
    pts /= scale_ref
    return pts.flatten()


def _softmax(x):
    e = np.exp(x - np.max(x, axis=-1, keepdims=True))
    return e / np.sum(e, axis=-1, keepdims=True)


def predict_proba(feat, kind, weights):
    """Đổi mảng đặc trưng thực (n, 63) thành xác suất (n, số lớp)."""
    if kind == "mlp":
        h = np.maximum(0, feat @ weights["W0"] + weights["b0"])
        h = np.maximum(0, h @ weights["W1"] + weights["b1"])
        return _softmax(h @ weights["W2"] + weights["b2"])
    return _softmax(feat @ weights["W"] + weights["b"])


def classify(landmarks, handedness_label, weights_path):
    """Trả về (chữ cái, độ tin cậy), ví dụ ('L', 0.97)."""
    kind, weights, classes = _load_weights(weights_path)
    feat = normalize_landmarks(landmarks, handedness_label).astype(np.float64).reshape(1, -1)
    probs = predict_proba(feat, kind, weights)[0]
    best_idx = int(np.argmax(probs))
    return str(classes[best_idx]), float(probs[best_idx])
