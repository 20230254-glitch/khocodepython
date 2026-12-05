"""Reproducible dataset benchmark for image-inpainting methods."""

from __future__ import annotations

import argparse
import csv
import json
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import fmean, pstdev
from typing import Any, Literal, Sequence

import cv2
import numpy as np
from PIL import Image

from algorithms.lama import InferenceDevice
from evaluation.comparison import (
    DEFAULT_METHODS,
    AlgorithmComparison,
    ComparisonMethod,
    compare_algorithms,
)
from evaluation.metrics import ImageQualityMetrics
from preprocessing.image_loader import load_image

MetricName = Literal["psnr_db", "ssim", "masked_psnr_db", "masked_ssim"]
MANIFEST_COLUMNS = ("filename", "source", "source_url", "license", "notes")
RESULT_COLUMNS = (
    "filename",
    "source",
    "source_url",
    "license",
    "mask_type",
    "seed",
    "width",
    "height",
    "mask_coverage_percent",
    "method",
    "status",
    "seconds",
    "psnr_db",
    "ssim",
    "masked_psnr_db",
    "masked_ssim",
    "error",
    "result_image",
    "case_directory",
)
SUMMARY_COLUMNS = (
    "method",
    "successful_cases",
    "failed_cases",
    "mean_seconds",
    "std_seconds",
    "mean_psnr_db_finite",
    "infinite_psnr_cases",
    "mean_ssim",
    "mean_masked_psnr_db_finite",
    "infinite_masked_psnr_cases",
    "mean_masked_ssim",
)
MASK_TYPES = ("rectangle", "brush")


def _safe_component(value: str) -> str:
    component = re.sub(r"[^A-Za-z0-9._-]+", "_", value).strip("._")
    if not component:
        raise ValueError(f"Tên không hợp lệ cho đường dẫn kết quả: {value!r}.")
    return component


def read_dataset_manifest(manifest_path: Path, dataset_dir: Path) -> list[dict[str, str]]:
    """Load an explicit image-provenance manifest and validate its local files."""
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Không tìm thấy manifest dữ liệu: {manifest_path}")

    with manifest_path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames is None:
            raise ValueError("Manifest rỗng hoặc thiếu dòng tiêu đề.")
        missing_columns = set(MANIFEST_COLUMNS[:4]) - set(reader.fieldnames)
        if missing_columns:
            raise ValueError(
                "Manifest thiếu cột bắt buộc: " + ", ".join(sorted(missing_columns))
            )
        entries = [
            {key: (row.get(key) or "").strip() for key in MANIFEST_COLUMNS}
            for row in reader
        ]

    if not entries:
        raise ValueError("Manifest không có ảnh nào.")

    filenames: set[str] = set()
    for entry in entries:
        filename = entry["filename"]
        if not filename or Path(filename).name != filename:
            raise ValueError(f"filename phải là tên file, không phải đường dẫn: {filename!r}.")
        if filename in filenames:
            raise ValueError(f"Manifest có filename bị trùng: {filename}")
        filenames.add(filename)
        if not entry["source"]:
            raise ValueError(f"Manifest chưa ghi nguồn cho ảnh: {filename}")
        if not entry["source_url"]:
            raise ValueError(f"Manifest chưa ghi URL nguồn cho ảnh: {filename}")
        if not entry["license"]:
            raise ValueError(
                f"Manifest chưa ghi giấy phép hoặc trạng thái kiểm tra cho ảnh: {filename}"
            )
        image_path = dataset_dir / filename
        if not image_path.is_file():
            raise FileNotFoundError(f"Không tìm thấy ảnh trong manifest: {image_path}")
    return sorted(entries, key=lambda entry: entry["filename"].casefold())


def make_mask(shape: tuple[int, int], mask_type: str, seed: int) -> np.ndarray:
    """Create a deterministic binary mask for controlled synthetic damage."""
    height, width = shape
    if height < 16 or width < 16:
        raise ValueError("Ảnh phải rộng và cao ít nhất 16 pixel để tạo mask.")
    if mask_type not in MASK_TYPES:
        raise ValueError(f"mask_type phải là một trong: {', '.join(MASK_TYPES)}.")

    mask = np.zeros((height, width), dtype=np.uint8)
    if mask_type == "rectangle":
        rect_width = max(8, round(width * 0.3))
        rect_height = max(8, round(height * 0.3))
        left = (width - rect_width) // 2
        top = (height - rect_height) // 2
        cv2.rectangle(
            mask,
            (left, top),
            (min(width - 1, left + rect_width - 1), min(height - 1, top + rect_height - 1)),
            255,
            thickness=cv2.FILLED,
        )
    else:
        random = np.random.default_rng(seed)
        stroke_width = max(3, round(min(height, width) * 0.045))
        for _ in range(4):
            start = (
                int(random.integers(0, width)),
                int(random.integers(0, height)),
            )
            end = (
                int(random.integers(0, width)),
                int(random.integers(0, height)),
            )
            cv2.line(mask, start, end, 255, thickness=stroke_width)
        if not np.any(mask):
            mask[height // 2, width // 2] = 255
    return mask


def _save_image(image: np.ndarray, destination: Path) -> None:
    if image.ndim == 2:
        output = image
    else:
        output = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    Image.fromarray(output).save(destination, format="PNG")


def _metric_value(
    metrics: ImageQualityMetrics | None,
    name: MetricName,
) -> float | None | str:
    return "" if metrics is None else getattr(metrics, name)


def _result_row(
    entry: dict[str, str],
    mask_type: str,
    seed: int,
    image: np.ndarray,
    coverage: float,
    result: AlgorithmComparison,
    result_image: str,
    case_directory: str,
) -> dict[str, Any]:
    metrics = result.metrics
    return {
        "filename": entry["filename"],
        "source": entry["source"],
        "source_url": entry["source_url"],
        "license": entry["license"],
        "mask_type": mask_type,
        "seed": seed,
        "width": image.shape[1],
        "height": image.shape[0],
        "mask_coverage_percent": round(coverage, 6),
        "method": result.method,
        "status": "success" if result.error is None else "error",
        "seconds": result.seconds,
        "psnr_db": _metric_value(metrics, "psnr_db"),
        "ssim": _metric_value(metrics, "ssim"),
        "masked_psnr_db": _metric_value(metrics, "masked_psnr_db"),
        "masked_ssim": _metric_value(metrics, "masked_ssim"),
        "error": result.error or "",
        "result_image": result_image,
        "case_directory": case_directory,
    }


def _finite_values(values: list[float]) -> tuple[float | str, int]:
    infinite_count = sum(np.isinf(value) for value in values)
    finite = [value for value in values if np.isfinite(value)]
    return (fmean(finite) if finite else "", infinite_count)


def _summary_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[row["method"]].append(row)

    summaries = []
    for method in (item for item in DEFAULT_METHODS if item in grouped):
        method_rows = grouped.get(method, [])
        successful = [row for row in method_rows if row["status"] == "success"]
        if successful:
            seconds = [float(row["seconds"]) for row in successful]
            psnr_values = [
                float(row["psnr_db"])
                for row in successful
                if row["psnr_db"] != ""
            ]
            masked_psnr_values = [
                float(row["masked_psnr_db"])
                for row in successful
                if row["masked_psnr_db"] != ""
            ]
            mean_psnr, infinite_psnr = _finite_values(psnr_values)
            mean_masked_psnr, infinite_masked_psnr = _finite_values(
                masked_psnr_values
            )
            mean_ssim = fmean(
                float(row["ssim"]) for row in successful if row["ssim"] != ""
            ) if any(row["ssim"] != "" for row in successful) else ""
            mean_masked_ssim = fmean(
                float(row["masked_ssim"])
                for row in successful
                if row["masked_ssim"] != ""
            ) if any(row["masked_ssim"] != "" for row in successful) else ""
            mean_seconds = fmean(seconds)
            std_seconds = pstdev(seconds)
        else:
            mean_psnr = ""
            infinite_psnr = 0
            mean_masked_psnr = ""
            infinite_masked_psnr = 0
            mean_ssim = ""
            mean_masked_ssim = ""
            mean_seconds = ""
            std_seconds = ""

        summaries.append(
            {
                "method": method,
                "successful_cases": len(successful),
                "failed_cases": len(method_rows) - len(successful),
                "mean_seconds": mean_seconds,
                "std_seconds": std_seconds,
                "mean_psnr_db_finite": mean_psnr,
                "infinite_psnr_cases": infinite_psnr,
                "mean_ssim": mean_ssim,
                "mean_masked_psnr_db_finite": mean_masked_psnr,
                "infinite_masked_psnr_cases": infinite_masked_psnr,
                "mean_masked_ssim": mean_masked_ssim,
            }
        )
    return summaries


def _write_csv(path: Path, columns: tuple[str, ...], rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def run_benchmark(
    dataset_dir: Path,
    manifest_path: Path,
    output_dir: Path,
    *,
    radius: int = 3,
    max_dimension: int = 512,
    seed: int = 2026,
    device: InferenceDevice = "auto",
    mask_types: Sequence[str] = MASK_TYPES,
    methods: Sequence[ComparisonMethod] = DEFAULT_METHODS,
) -> tuple[Path, Path]:
    """Run all selected methods on clean images with deterministic synthetic masks."""
    if isinstance(radius, bool) or not isinstance(radius, int) or radius <= 0:
        raise ValueError("radius phải là số nguyên dương.")
    if isinstance(max_dimension, bool) or not isinstance(max_dimension, int) or max_dimension < 16:
        raise ValueError("max_dimension phải là số nguyên từ 16 trở lên.")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed phải là số nguyên.")
    if device not in {"auto", "cpu", "cuda"}:
        raise ValueError("device phải là 'auto', 'cpu' hoặc 'cuda'.")
    if not mask_types or len(set(mask_types)) != len(mask_types):
        raise ValueError("mask_types phải không rỗng và không trùng lặp.")
    unsupported_masks = set(mask_types) - set(MASK_TYPES)
    if unsupported_masks:
        raise ValueError(f"Loại mask không được hỗ trợ: {sorted(unsupported_masks)}.")
    if not methods or len(set(methods)) != len(methods):
        raise ValueError("methods phải không rỗng và không trùng lặp.")
    unsupported_methods = set(methods) - set(DEFAULT_METHODS)
    if unsupported_methods:
        raise ValueError(
            f"Thuật toán không được hỗ trợ: {sorted(unsupported_methods)}."
        )
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError(
            f"Thư mục kết quả không rỗng: {output_dir}. Hãy chọn thư mục chạy mới."
        )

    entries = read_dataset_manifest(manifest_path, dataset_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    cases_root = output_dir / "cases"
    cases_root.mkdir()

    result_rows: list[dict[str, Any]] = []
    for image_index, entry in enumerate(entries):
        image_path = dataset_dir / entry["filename"]
        reference = load_image(image_path, max_dimension=max_dimension)
        if min(reference.shape[:2]) < 16:
            raise ValueError(
                f"Ảnh {entry['filename']} quá nhỏ sau tiền xử lý: {reference.shape}."
            )

        for mask_index, mask_type in enumerate(mask_types):
            case_seed = seed + image_index * len(mask_types) + mask_index
            mask = make_mask(reference.shape[:2], mask_type, case_seed)
            damaged = reference.copy()
            damaged[mask > 0] = 0
            coverage = float(np.count_nonzero(mask) / mask.size * 100)

            image_component = _safe_component(Path(entry["filename"]).stem)
            case_name = (
                f"{image_index + 1:03d}_{image_component}_"
                f"{mask_type}_seed{case_seed}"
            )
            case_dir = cases_root / case_name
            case_dir.mkdir()
            _save_image(reference, case_dir / "reference.png")
            _save_image(damaged, case_dir / "damaged.png")
            _save_image(mask, case_dir / "mask.png")

            comparisons = compare_algorithms(
                damaged,
                mask,
                reference=reference,
                radius=radius,
                device=device,
                methods=methods,
            )
            for comparison in comparisons:
                result_filename = ""
                if comparison.image is not None:
                    result_path = case_dir / f"{_safe_component(comparison.method)}.png"
                    _save_image(comparison.image, result_path)
                    result_filename = str(result_path.relative_to(output_dir))
                result_rows.append(
                    _result_row(
                        entry,
                        mask_type,
                        case_seed,
                        reference,
                        coverage,
                        comparison,
                        result_filename,
                        str(case_dir.relative_to(output_dir)),
                    )
                )

    results_path = output_dir / "results.csv"
    summary_path = output_dir / "summary.csv"
    _write_csv(results_path, RESULT_COLUMNS, result_rows)
    _write_csv(summary_path, SUMMARY_COLUMNS, _summary_rows(result_rows))

    config = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset_directory": str(dataset_dir.resolve()),
        "manifest_path": str(manifest_path.resolve()),
        "images": entries,
        "mask_types": list(mask_types),
        "seed": seed,
        "radius": radius,
        "max_dimension": max_dimension,
        "device": device,
        "methods": list(methods),
        "synthetic_damage": "pixels under the mask are set to black (0) before inpainting",
        "preprocessing": "Pillow decode; uint8; color converted to BGR; optional aspect-preserving downscale",
        "results_csv": results_path.name,
        "summary_csv": summary_path.name,
    }
    (output_dir / "experiment.json").write_text(
        json.dumps(config, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return results_path, summary_path


def _parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Chạy benchmark inpainting trên ảnh sạch và mask tổng hợp cố định."
    )
    root = Path(__file__).resolve().parents[1]
    parser.add_argument(
        "--dataset", type=Path, default=root / "dataset" / "original"
    )
    parser.add_argument(
        "--manifest", type=Path, default=root / "dataset" / "manifest.csv"
    )
    parser.add_argument("--output", type=Path)
    parser.add_argument("--radius", type=int, default=3)
    parser.add_argument("--max-dimension", type=int, default=512)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto")
    parser.add_argument("--masks", nargs="+", choices=MASK_TYPES, default=list(MASK_TYPES))
    parser.add_argument("--skip-lama", action="store_true", help="Chỉ chạy hai thuật toán OpenCV.")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = _parse_args(argv)
    root = Path(__file__).resolve().parents[1]
    output_dir = args.output or (
        root / "results" / f"benchmark_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    )
    methods: tuple[ComparisonMethod, ...] = (
        ("Telea", "Navier-Stokes")
        if args.skip_lama
        else DEFAULT_METHODS
    )
    results_path, summary_path = run_benchmark(
        args.dataset,
        args.manifest,
        output_dir,
        radius=args.radius,
        max_dimension=args.max_dimension,
        seed=args.seed,
        device=args.device,
        mask_types=args.masks,
        methods=methods,
    )
    print(f"Chi tiết từng ảnh / mask: {results_path}")
    print(f"Tổng hợp theo thuật toán: {summary_path}")
    print(f"Thiết lập và nguồn ảnh: {output_dir / 'experiment.json'}")
    with results_path.open("r", encoding="utf-8-sig", newline="") as stream:
        failed_rows = [
            row for row in csv.DictReader(stream) if row["status"] == "error"
        ]
    if failed_rows:
        failed_methods = sorted({row["method"] for row in failed_rows})
        print(
            f"CẢNH BÁO: {len(failed_rows)} lượt chạy lỗi "
            f"({', '.join(failed_methods)}); xem cột error trong {results_path}."
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
