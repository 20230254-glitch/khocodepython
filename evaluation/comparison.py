"""Run the inpainting algorithms on one image and compare their results."""

from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter
from typing import Callable, Literal, Sequence

import numpy as np

from algorithms.lama import InferenceDevice, lama_inpainting
from algorithms.navier_stokes import navier_stokes_inpainting
from algorithms.telea import telea_inpainting
from preprocessing.mask_processor import normalize_mask

from .metrics import ImageQualityMetrics, compute_quality_metrics, validate_image_pair

ComparisonMethod = Literal["Telea", "Navier-Stokes", "LaMa"]
DEFAULT_METHODS: tuple[ComparisonMethod, ...] = ("Telea", "Navier-Stokes", "LaMa")


@dataclass(frozen=True)
class AlgorithmComparison:
    method: str
    seconds: float
    image: np.ndarray | None
    metrics: ImageQualityMetrics | None
    error: str | None


def compare_algorithms(
    image: np.ndarray,
    mask: np.ndarray,
    reference: np.ndarray | None = None,
    radius: int = 3,
    device: InferenceDevice = "auto",
    methods: Sequence[ComparisonMethod] = DEFAULT_METHODS,
) -> list[AlgorithmComparison]:
    """Compare Telea, Navier-Stokes, and LaMa for the same input and mask."""
    validate_image_pair(image, image)
    normalized_mask = normalize_mask(mask, image.shape[:2])
    if not np.any(normalized_mask):
        raise ValueError("Mask phải chứa ít nhất một pixel được chọn.")
    if isinstance(radius, bool) or not isinstance(radius, int) or radius <= 0:
        raise ValueError("radius phải là số nguyên dương.")
    if reference is not None:
        validate_image_pair(reference, image)
    if not methods:
        raise ValueError("methods phải chứa ít nhất một thuật toán.")
    if len(set(methods)) != len(methods):
        raise ValueError("methods không được chứa thuật toán trùng lặp.")
    unsupported_methods = set(methods) - set(DEFAULT_METHODS)
    if unsupported_methods:
        raise ValueError(f"Thuật toán không được hỗ trợ: {sorted(unsupported_methods)}.")

    algorithms: dict[ComparisonMethod, Callable[[], np.ndarray]] = {
        "Telea": lambda: telea_inpainting(image, normalized_mask, radius),
        "Navier-Stokes": lambda: navier_stokes_inpainting(
            image, normalized_mask, radius
        ),
        "LaMa": lambda: lama_inpainting(image, normalized_mask, device=device),
    }
    results: list[AlgorithmComparison] = []
    for method in methods:
        run = algorithms[method]
        started = perf_counter()
        try:
            restored = run()
            seconds = perf_counter() - started
            if restored.shape != image.shape or restored.dtype != np.uint8:
                raise RuntimeError(
                    f"{method} returned invalid output: "
                    f"shape={restored.shape}, dtype={restored.dtype}."
                )
            metrics = (
                compute_quality_metrics(reference, restored, normalized_mask)
                if reference is not None
                else None
            )
        except (FileNotFoundError, OSError, RuntimeError, TypeError, ValueError) as error:
            results.append(
                AlgorithmComparison(
                    method=method,
                    seconds=perf_counter() - started,
                    image=None,
                    metrics=None,
                    error=str(error),
                )
            )
        else:
            results.append(
                AlgorithmComparison(
                    method=method,
                    seconds=seconds,
                    image=restored,
                    metrics=metrics,
                    error=None,
                )
            )
    return results
