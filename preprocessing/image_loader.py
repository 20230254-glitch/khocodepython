"""Đọc ảnh và chuẩn hóa ảnh màu theo quy ước kênh của OpenCV."""

from __future__ import annotations

from io import BytesIO
from os import PathLike
from pathlib import Path
from typing import BinaryIO

import numpy as np
from PIL import Image, UnidentifiedImageError

ImageSource = str | PathLike[str] | bytes | bytearray | BinaryIO | Image.Image


def load_image(
    source: ImageSource,
    max_dimension: int | None = None,
) -> np.ndarray:
    """Đọc ảnh xám hoặc màu; ảnh màu được trả về theo thứ tự kênh BGR.

    Có thể truyền đường dẫn, bytes, file-like object hoặc PIL Image. Nếu đặt
    ``max_dimension``, ảnh được thu nhỏ đồng bộ theo tỉ lệ; không phóng lớn ảnh.
    """
    if max_dimension is not None and (
        isinstance(max_dimension, bool)
        or not isinstance(max_dimension, int)
        or max_dimension <= 0
    ):
        raise ValueError("max_dimension phải là số nguyên dương hoặc None.")

    try:
        if isinstance(source, Image.Image):
            pil_image = source.copy()
        elif isinstance(source, (bytes, bytearray)):
            pil_image = Image.open(BytesIO(source))
        elif hasattr(source, "read"):
            pil_image = Image.open(source)
        elif isinstance(source, (str, PathLike)):
            pil_image = Image.open(Path(source))
        else:
            raise TypeError("source phải là đường dẫn, bytes, file hoặc PIL Image.")

        with pil_image:
            if pil_image.width <= 0 or pil_image.height <= 0:
                raise ValueError("Ảnh đầu vào có kích thước không hợp lệ.")
            if pil_image.mode == "L":
                image = np.asarray(pil_image, dtype=np.uint8).copy()
            else:
                rgb_image = pil_image.convert("RGB")
                image = np.asarray(rgb_image, dtype=np.uint8)
                # Pillow dùng RGB, còn OpenCV dùng BGR.
                image = np.ascontiguousarray(image[:, :, ::-1])
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError(f"Không thể đọc ảnh đầu vào: {exc}") from exc

    if max_dimension is not None and max(image.shape[:2]) > max_dimension:
        scale = max_dimension / max(image.shape[:2])
        new_width = max(1, round(image.shape[1] * scale))
        new_height = max(1, round(image.shape[0] * scale))
        from PIL import Image as PILImage

        pil_resampling = getattr(PILImage, "Resampling", PILImage).LANCZOS
        # Resize ảnh màu BGR theo từng kênh; thứ tự kênh không bị tráo đổi.
        image = np.asarray(
            Image.fromarray(image).resize(
                (new_width, new_height),
                resample=pil_resampling,
            ),
            dtype=np.uint8,
        )
        if image.ndim == 3:
            image = np.ascontiguousarray(image)

    return image
