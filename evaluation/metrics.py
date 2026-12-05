"""Quality metrics for comparing restored images with clean references."""

from __future__ import annotations

from dataclasses import dataclass
from math import inf, log10

import numpy as np
from skimage.metrics import structural_similarity

from preprocessing.mask_processor import normalize_mask


@dataclass(frozen=True)
class ImageQualityMetrics:
    psnr_db: float
    ssim: float
    masked_psnr_db: float | None
    masked_ssim: float | None


def _validate_image(image: np.ndarray, name: str) -> None:
    if not isinstance(image, np.ndarray):
        raise TypeError(f"{name} phải là NumPy array.")
    if image.dtype != np.uint8:
        raise TypeError(f"{name} phải có kiểu uint8.")
    if image.ndim == 2:
        return
    if image.ndim == 3 and image.shape[2] == 3:
        return
    raise ValueError(f"{name} phải là ảnh grayscale hoặc ảnh màu 3 kênh.")


def validate_image_pair(reference: np.ndarray, candidate: np.ndarray) -> None:
    """Validate matching 8-bit grayscale or three-channel images."""
    _validate_image(reference, "Ảnh tham chiếu")
    _validate_image(candidate, "Ảnh kết quả")
    if reference.shape != candidate.shape:
        raise ValueError(
            "Ảnh tham chiếu và ảnh kết quả phải cùng kích thước: "
            f"{reference.shape} != {candidate.shape}."
        )
    if min(reference.shape[:2]) < 3:
        raise ValueError("Ảnh phải rộng và cao ít nhất 3 pixel để tính SSIM.")


def _psnr(reference: np.ndarray, candidate: np.ndarray) -> float:
    difference = reference.astype(np.float64) - candidate.astype(np.float64)
    mean_squared_error = float(np.mean(np.square(difference)))
    if mean_squared_error == 0:
        return inf
    return 10 * log10((255**2) / mean_squared_error)


def compute_quality_metrics(
    reference: np.ndarray,
    candidate: np.ndarray,
    mask: np.ndarray | None = None,
) -> ImageQualityMetrics:
    """Compute full-image and optional in-mask PSNR/SSIM against a reference."""
    validate_image_pair(reference, candidate)

    channel_axis = -1 if reference.ndim == 3 else None
    smallest_dimension = min(reference.shape[:2])
    window_size = min(7, smallest_dimension)
    if window_size % 2 == 0:
        window_size -= 1

    psnr_db = _psnr(reference, candidate)
    ssim, ssim_map = structural_similarity(
        reference,
        candidate,
        data_range=255,
        channel_axis=channel_axis,
        win_size=window_size,
        full=True,
    )

    if mask is None:
        return ImageQualityMetrics(
            psnr_db=psnr_db,
            ssim=float(ssim),
            masked_psnr_db=None,
            masked_ssim=None,
        )

    binary_mask = normalize_mask(mask, reference.shape[:2]) > 0
    if not np.any(binary_mask):
        raise ValueError("Mask phải chứa ít nhất một pixel được chọn.")

    masked_psnr = _psnr(reference[binary_mask], candidate[binary_mask])
    masked_ssim = float(np.mean(ssim_map[binary_mask]))
    return ImageQualityMetrics(
        psnr_db=psnr_db,
        ssim=float(ssim),
        masked_psnr_db=masked_psnr,
        masked_ssim=masked_ssim,
    )
