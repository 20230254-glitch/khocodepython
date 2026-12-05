"""Chuẩn hóa mask inpainting thành ảnh xám 8-bit nhị phân."""

from __future__ import annotations

from io import BytesIO
from os import PathLike
from typing import BinaryIO

import cv2
import numpy as np
from PIL import Image, UnidentifiedImageError

MaskSource = np.ndarray | str | PathLike[str] | bytes | bytearray | BinaryIO | Image.Image


def normalize_mask(
    mask: np.ndarray | Image.Image,
    expected_shape: tuple[int, int] | None = None,
) -> np.ndarray:
    """Đưa mask về một kênh uint8, chỉ gồm 0 và 255.

    Mọi giá trị khác 0 được xem là vùng cần khôi phục. ``expected_shape`` có
    định dạng (chiều cao, chiều rộng); sai kích thước sẽ báo lỗi, không tự resize.
    """
    if isinstance(mask, Image.Image):
        array = np.asarray(mask)
    elif isinstance(mask, np.ndarray):
        array = mask
    else:
        raise TypeError("mask phải là NumPy array hoặc PIL Image.")

    if array.size == 0:
        raise ValueError("Mask không được rỗng.")
    if array.ndim == 3:
        if array.shape[2] == 1:
            array = array[:, :, 0]
        elif array.shape[2] in (3, 4):
            array = np.max(array[:, :, :3], axis=2)
        else:
            raise ValueError("Mask phải có 1, 3 hoặc 4 kênh.")
    elif array.ndim != 2:
        raise ValueError("Mask phải là ảnh 2D hoặc ảnh nhiều kênh.")

    if (
        not np.issubdtype(array.dtype, np.number)
        and array.dtype != np.bool_
    ) or np.issubdtype(array.dtype, np.complexfloating):
        raise TypeError("Mask phải có kiểu dữ liệu số hoặc boolean.")
    if np.issubdtype(array.dtype, np.floating) and not np.isfinite(array).all():
        raise ValueError("Mask chứa giá trị NaN hoặc vô hạn.")

    normalized = np.where(array > 0, 255, 0).astype(np.uint8)
    if expected_shape is not None:
        if (
            len(expected_shape) != 2
            or any(
                isinstance(dimension, bool)
                or not isinstance(dimension, (int, np.integer))
                or dimension <= 0
                for dimension in expected_shape
            )
        ):
            raise ValueError("expected_shape phải gồm (height, width) dương.")
        if normalized.shape != tuple(expected_shape):
            raise ValueError(
                "Kích thước mask không khớp ảnh: "
                f"mask={normalized.shape}, ảnh={tuple(expected_shape)}."
            )
    return np.ascontiguousarray(normalized)


def load_mask(
    source: MaskSource,
    expected_shape: tuple[int, int] | None = None,
) -> np.ndarray:
    """Đọc mask từ ảnh, chuyển sang grayscale và chuẩn hóa 0/255."""
    try:
        if isinstance(source, np.ndarray):
            return normalize_mask(source, expected_shape)
        if isinstance(source, Image.Image):
            pil_image = source.copy()
        elif isinstance(source, (bytes, bytearray)):
            pil_image = Image.open(BytesIO(source))
        elif hasattr(source, "read"):
            pil_image = Image.open(source)
        elif isinstance(source, (str, PathLike)):
            pil_image = Image.open(source)
        else:
            raise TypeError("source phải là ảnh, đường dẫn, bytes hoặc file.")

        with pil_image:
            grayscale = pil_image.convert("L")
            array = np.asarray(grayscale, dtype=np.uint8)
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError(f"Không thể đọc mask: {exc}") from exc

    return normalize_mask(array, expected_shape)


def resize_mask(mask: np.ndarray | Image.Image, target_shape: tuple[int, int]) -> np.ndarray:
    """Resize mask theo (height, width), giữ các pixel nhị phân nguyên vẹn."""
    normalized = normalize_mask(mask)
    if (
        len(target_shape) != 2
        or any(
            isinstance(dimension, bool)
            or not isinstance(dimension, (int, np.integer))
            or dimension <= 0
            for dimension in target_shape
        )
    ):
        raise ValueError("target_shape phải gồm (height, width) dương.")
    height, width = map(int, target_shape)
    # Nearest-neighbor tránh tạo các giá trị xám ở biên vùng mask.
    resized = cv2.resize(
        normalized,
        (width, height),
        interpolation=cv2.INTER_NEAREST,
    )
    return normalize_mask(resized, (height, width))
