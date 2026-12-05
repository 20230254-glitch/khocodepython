"""Khôi phục vùng ảnh bằng thuật toán Telea của OpenCV."""

import cv2
import numpy as np

from algorithms._validation import validate_inpainting_inputs


def telea_inpainting(
    image: np.ndarray,
    mask: np.ndarray,
    radius: int | float = 3,
) -> np.ndarray:
    """Khôi phục vùng trắng trong mask bằng ``cv2.INPAINT_TELEA``.

    Ảnh màu dùng thứ tự BGR. Ảnh đầu vào không bị thay đổi; pixel ngoài vùng
    mask được giữ nguyên.
    """
    source, normalized_mask, inpaint_radius = validate_inpainting_inputs(
        image,
        mask,
        radius,
    )
    restored = cv2.inpaint(
        source,
        normalized_mask,
        inpaint_radius,
        cv2.INPAINT_TELEA,
    )
    restored[normalized_mask == 0] = source[normalized_mask == 0]
    return restored
