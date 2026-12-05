"""Tiện ích chuyển đổi và hiển thị ảnh trong giao diện."""

from __future__ import annotations

from io import BytesIO

import cv2
import numpy as np
from PIL import Image

from preprocessing.mask_processor import resize_mask


def image_to_rgb(image: np.ndarray) -> np.ndarray:
    """Chuyển ảnh OpenCV BGR/grayscale thành RGB để hiển thị."""
    if image.ndim == 2:
        return cv2.cvtColor(image, cv2.COLOR_GRAY2RGB)
    if image.ndim == 3 and image.shape[2] == 3:
        return cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    raise ValueError("Ảnh phải là grayscale hoặc BGR 3 kênh.")


def mask_from_canvas(
    canvas_image: np.ndarray,
    background_rgb: np.ndarray,
    target_shape: tuple[int, int],
    difference_threshold: int = 25,
) -> np.ndarray:
    """Tạo mask trắng từ nét vẽ canvas rồi quy đổi về kích thước ảnh gốc."""
    if canvas_image.ndim != 3 or canvas_image.shape[2] not in (3, 4):
        raise ValueError("Canvas phải trả về ảnh RGB hoặc RGBA.")
    if background_rgb.ndim != 3 or background_rgb.shape[2] != 3:
        raise ValueError("background_rgb phải là ảnh RGB 3 kênh.")
    if canvas_image.shape[:2] != background_rgb.shape[:2]:
        raise ValueError("Kích thước canvas và ảnh nền không khớp.")
    if (
        isinstance(difference_threshold, bool)
        or not isinstance(difference_threshold, int)
        or not 0 <= difference_threshold <= 255
    ):
        raise ValueError("difference_threshold phải nằm trong khoảng 0-255.")

    if canvas_image.shape[2] == 4:
        display_mask = np.where(canvas_image[:, :, 3] > 0, 255, 0).astype(np.uint8)
    else:
        drawn_rgb = canvas_image.astype(np.int16)
        base_rgb = background_rgb.astype(np.int16)
        difference = np.max(np.abs(drawn_rgb - base_rgb), axis=2)
        display_mask = np.where(difference > difference_threshold, 255, 0).astype(
            np.uint8
        )
    return resize_mask(display_mask, target_shape)


def overlay_mask(
    image_rgb: np.ndarray,
    mask: np.ndarray,
    color: tuple[int, int, int] = (255, 55, 75),
    alpha: float = 0.45,
) -> np.ndarray:
    """Hiển thị mask bán trong suốt trên ảnh RGB mà không sửa ảnh đầu vào."""
    if image_rgb.ndim != 3 or image_rgb.shape[2] != 3:
        raise ValueError("image_rgb phải có 3 kênh.")
    if mask.shape != image_rgb.shape[:2]:
        raise ValueError("Kích thước mask không khớp ảnh.")
    if not 0 <= alpha <= 1:
        raise ValueError("alpha phải nằm trong khoảng 0-1.")

    result = image_rgb.copy()
    selected = mask > 0
    overlay = np.asarray(color, dtype=np.float32)
    result[selected] = np.clip(
        image_rgb[selected].astype(np.float32) * (1 - alpha) + overlay * alpha,
        0,
        255,
    ).astype(np.uint8)
    return result


def encode_png(image: np.ndarray) -> bytes:
    """Mã hóa ảnh BGR/grayscale thành PNG bytes để tải xuống."""
    if image.ndim == 2:
        output = image
    elif image.ndim == 3 and image.shape[2] == 3:
        output = image_to_rgb(image)
    else:
        raise ValueError("Ảnh phải là grayscale hoặc BGR 3 kênh.")

    buffer = BytesIO()
    Image.fromarray(output).save(buffer, format="PNG")
    return buffer.getvalue()
