"""Export inpainting comparison results."""

from __future__ import annotations

import csv
from io import StringIO
from collections.abc import Sequence

from .comparison import AlgorithmComparison


def comparison_results_to_csv(results: Sequence[AlgorithmComparison]) -> bytes:
    """Serialize comparison metrics and per-algorithm errors as UTF-8 CSV."""
    output = StringIO(newline="")
    columns = (
        "method",
        "status",
        "seconds",
        "psnr_db",
        "ssim",
        "masked_psnr_db",
        "masked_ssim",
        "error",
    )
    writer = csv.DictWriter(output, fieldnames=columns)
    writer.writeheader()
    for result in results:
        metrics = result.metrics
        writer.writerow(
            {
                "method": result.method,
                "status": "success" if result.error is None else "error",
                "seconds": result.seconds,
                "psnr_db": metrics.psnr_db if metrics is not None else "",
                "ssim": metrics.ssim if metrics is not None else "",
                "masked_psnr_db": (
                    metrics.masked_psnr_db if metrics is not None else ""
                ),
                "masked_ssim": (
                    metrics.masked_ssim if metrics is not None else ""
                ),
                "error": result.error or "",
            }
        )
    return output.getvalue().encode("utf-8-sig")
