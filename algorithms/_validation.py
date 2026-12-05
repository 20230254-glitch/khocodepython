"""Kiểm tra và chuẩn hóa đầu vào dùng chung cho thuật toán OpenCV."""

from __future__ import annotations

import math

import numpy as np

from preprocessing.mask_processor import normalize_mask


def validate_inpainting_inputs(
    image: np.ndarray,
    mask: np.ndarray,
    radius: int | float,
) -> tuple[np.ndarray, np.ndarray, float]:
    """Kiểm tra ảnh/mask, trả về bản sao ảnh và radius hợp lệ."""
    if not isinstance(image, np.ndarray):
        raise TypeError("image phải là NumPy array.")
    if image.size == 0:
        raise ValueError("Ảnh đầu vào không được rỗng.")
    if image.dtype != np.uint8:
        raise TypeError("Ảnh đầu vào phải có kiểu uint8.")
    if image.ndim == 2:
        image_shape = image.shape
    elif image.ndim == 3 and image.shape[2] == 3:
        image_shape = image.shape[:2]
    else:
        raise ValueError("Ảnh phải là grayscale hoặc ảnh màu 3 kênh.")
    if not image.flags.c_contiguous:
        image = np.ascontiguousarray(image)

    if isinstance(radius, bool) or not isinstance(radius, (int, float)):
        raise TypeError("radius phải là số dương.")
    if not math.isfinite(radius) or radius <= 0:
        raise ValueError("radius phải là số hữu hạn lớn hơn 0.")

    normalized_mask = normalize_mask(mask, image_shape)
    return image.copy(), normalized_mask, float(radius)
