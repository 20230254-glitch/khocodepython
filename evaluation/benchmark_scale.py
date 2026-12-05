"""Compare classic inpainting and LaMa checkpoints on a held-out image set."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import time
from datetime import datetime, timezone
from pathlib import Path
from statistics import fmean, pstdev
from typing import Any

import cv2
import numpy as np
import torch
from PIL import Image, ImageOps
from scipy.stats import t

from algorithms.navier_stokes import navier_stokes_inpainting
from algorithms.telea import telea_inpainting
from evaluation.benchmark import make_mask, read_dataset_manifest
from evaluation.metrics import compute_quality_metrics

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = ROOT / "dataset" / "open_images_validation_2500"
DEFAULT_OUTPUT = ROOT / "results" / "open_images_validation_2500_comparison"
DEFAULT_PRETRAINED = (
    Path.home()
    / "AppData"
    / "Local"
    / "Image_Inpainting_Project"
    / "models"
    / "lama"
    / "torch"
    / "hub"
    / "checkpoints"
    / "big-lama.pt"
)
DEFAULT_2500_CHECKPOINT = (
    Path.home()
    / "AppData"
    / "Local"
    / "Image_Inpainting_Project"
    / "lama_finetune_wall150"
    / "source_2500.pt"
)
DEFAULT_WALL_CHECKPOINT = (
    Path.home()
    / "AppData"
    / "Local"
    / "Image_Inpainting_Project"
    / "lama_finetune_wall150_best"
    / "lama_finetuned.pt"
)
RESULT_COLUMNS = (
    "filename",
    "source_url",
    "license",
    "seed",
    "image_size",
    "mask_type",
    "mask_coverage_percent",
    "method",
    "checkpoint_sha256",
    "status",
    "seconds",
    "psnr_db",
    "ssim",
    "masked_psnr_db",
    "masked_ssim",
    "error",
)


def _read_reference(path: Path, size: int) -> np.ndarray:
    try:
        with Image.open(path) as source:
            image = ImageOps.exif_transpose(source).convert("RGB")
            image = ImageOps.fit(
                image,
                (size, size),
                method=Image.Resampling.LANCZOS,
                centering=(0.5, 0.5),
            )
            return np.asarray(image, dtype=np.uint8).copy()
    except OSError as error:
        raise ValueError(f"Không thể đọc ảnh {path}: {error}") from error


def _make_model_input(
    reference: np.ndarray,
    mask: np.ndarray,
) -> tuple[torch.Tensor, torch.Tensor]:
    image_tensor = torch.from_numpy(
        (reference.astype(np.float32) / 255.0).transpose(2, 0, 1).copy()
    ).unsqueeze(0)
    mask_tensor = torch.from_numpy((mask[None, None] > 0).astype(np.float32))
    return image_tensor, mask_tensor


def _checkpoint_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _new_row(
    entry: dict[str, str],
    seed: int,
    size: int,
    mask: np.ndarray,
    method: str,
    digest: str,
) -> dict[str, Any]:
    return {
        "filename": entry["filename"],
        "source_url": entry["source_url"],
        "license": entry["license"],
        "seed": seed,
        "image_size": size,
        "mask_type": "brush",
        "mask_coverage_percent": round(float(np.count_nonzero(mask) / mask.size * 100), 6),
        "method": method,
        "checkpoint_sha256": digest,
        "status": "error",
        "seconds": "",
        "psnr_db": "",
        "ssim": "",
        "masked_psnr_db": "",
        "masked_ssim": "",
        "error": "",
    }


def _add_metrics(
    row: dict[str, Any],
    reference: np.ndarray,
    restored: np.ndarray,
    mask: np.ndarray,
    seconds: float,
) -> None:
    metrics = compute_quality_metrics(reference, restored, mask)
    row.update(
        {
            "status": "success",
            "seconds": seconds,
            "psnr_db": metrics.psnr_db,
            "ssim": metrics.ssim,
            "masked_psnr_db": metrics.masked_psnr_db,
            "masked_ssim": metrics.masked_ssim,
        }
    )


def _summarize(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    methods = list(dict.fromkeys(row["method"] for row in rows))
    summaries = []
    for method in methods:
        method_rows = [row for row in rows if row["method"] == method]
        successful = [row for row in method_rows if row["status"] == "success"]
        summaries.append(
            {
                "method": method,
                "successful_cases": len(successful),
                "failed_cases": len(method_rows) - len(successful),
                "mean_seconds": fmean(float(row["seconds"]) for row in successful)
                if successful
                else "",
                "median_seconds": float(
                    np.median([float(row["seconds"]) for row in successful])
                )
                if successful
                else "",
                "std_seconds": pstdev(float(row["seconds"]) for row in successful)
                if successful
                else "",
                "mean_psnr_db": fmean(float(row["psnr_db"]) for row in successful)
                if successful
                else "",
                "mean_ssim": fmean(float(row["ssim"]) for row in successful)
                if successful
                else "",
                "mean_masked_psnr_db": fmean(
                    float(row["masked_psnr_db"]) for row in successful
                )
                if successful
                else "",
                "mean_masked_ssim": fmean(
                    float(row["masked_ssim"]) for row in successful
                )
                if successful
                else "",
            }
        )
    return summaries


def _paired_deltas(
    rows: list[dict[str, Any]],
    baseline: str,
    candidates: list[str],
) -> dict[str, dict[str, dict[str, Any]]]:
    by_method = {
        method: {
            row["filename"]: row
            for row in rows
            if row["method"] == method and row["status"] == "success"
        }
        for method in [baseline, *candidates]
    }
    baseline_rows = by_method[baseline]
    results: dict[str, dict[str, dict[str, Any]]] = {}
    for candidate in candidates:
        common = sorted(set(baseline_rows) & set(by_method[candidate]))
        if len(common) < 2:
            raise ValueError(
                f"Cần ít nhất hai cặp kết quả thành công để so sánh {candidate}."
            )
        results[candidate] = {}
        for metric in ("masked_psnr_db", "masked_ssim"):
            deltas = np.asarray(
                [
                    float(by_method[candidate][name][metric])
                    - float(baseline_rows[name][metric])
                    for name in common
                ],
                dtype=np.float64,
            )
            mean_delta = float(np.mean(deltas))
            standard_deviation = float(np.std(deltas, ddof=1))
            margin = float(
                t.ppf(0.975, len(deltas) - 1)
                * standard_deviation
                / np.sqrt(len(deltas))
            )
            results[candidate][metric] = {
                "paired_cases": len(common),
                "mean_delta": mean_delta,
                "median_delta": float(np.median(deltas)),
                "improved_cases": int(np.count_nonzero(deltas > 0)),
                "worse_cases": int(np.count_nonzero(deltas < 0)),
                "ci95_t": [mean_delta - margin, mean_delta + margin],
            }
    return results


def _write_csv(path: Path, columns: tuple[str, ...], rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def _report_progress(method: str, index: int, total: int) -> None:
    if index == 0 or (index + 1) % 100 == 0 or index + 1 == total:
        print(f"{method}: {index + 1}/{total}", flush=True)


def _save_sample(
    output_dir: Path,
    index: int,
    entry: dict[str, str],
    reference: np.ndarray,
    damaged: np.ndarray,
    mask: np.ndarray,
    restored: np.ndarray,
    method: str,
) -> None:
    if index >= 6:
        return
    case_dir = output_dir / "sample_cases" / f"{index + 1:02d}_{Path(entry['filename']).stem}"
    case_dir.mkdir(parents=True, exist_ok=True)
    for name, image in (
        ("reference.png", reference),
        ("damaged.png", damaged),
        ("mask.png", mask),
        (f"{method.replace(' ', '_')}.png", restored),
    ):
        Image.fromarray(image).save(case_dir / name)


def _load_case(
    index: int,
    entry: dict[str, str],
    dataset_dir: Path,
    size: int,
    seed: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    reference = _read_reference(dataset_dir / entry["filename"], size)
    mask = make_mask((size, size), "brush", seed + index)
    damaged = reference.copy()
    damaged[mask > 0] = 0
    return reference, damaged, mask


def run_scaled_benchmark(
    dataset_dir: Path,
    manifest_path: Path,
    output_dir: Path,
    *,
    pretrained_checkpoint: Path,
    checkpoint_2500: Path,
    checkpoint_wall: Path,
    image_size: int = 256,
    seed: int = 2026,
    radius: int = 3,
    device_name: str = "cpu",
) -> Path:
    if image_size < 32 or image_size % 8:
        raise ValueError("image_size phải >= 32 và chia hết cho 8.")
    if radius <= 0 or seed < 0:
        raise ValueError("radius phải dương và seed không âm.")
    if device_name not in {"cpu", "cuda"}:
        raise ValueError("device phải là cpu hoặc cuda.")
    if device_name == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("Đã chọn CUDA nhưng PyTorch không phát hiện GPU tương thích.")
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError(f"Thư mục kết quả không rỗng: {output_dir}")
    checkpoint_paths = {
        "LaMa pretrained": pretrained_checkpoint,
        "LaMa + 2.500 train": checkpoint_2500,
        "LaMa + 2.500 + 150 tường": checkpoint_wall,
    }
    for path in checkpoint_paths.values():
        if not path.is_file():
            raise FileNotFoundError(f"Không tìm thấy checkpoint: {path}")

    entries = read_dataset_manifest(manifest_path, dataset_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []

    classic_methods = (
        ("Telea", telea_inpainting),
        ("Navier-Stokes", navier_stokes_inpainting),
    )
    for index, entry in enumerate(entries):
        reference, damaged, mask = _load_case(
            index, entry, dataset_dir, image_size, seed
        )
        damaged_bgr = cv2.cvtColor(damaged, cv2.COLOR_RGB2BGR)
        case_seed = seed + index
        for method, function in classic_methods:
            row = _new_row(entry, case_seed, image_size, mask, method, "")
            try:
                started = time.perf_counter()
                restored_bgr = function(damaged_bgr, mask, radius)
                elapsed = time.perf_counter() - started
                restored = cv2.cvtColor(restored_bgr, cv2.COLOR_BGR2RGB)
                _add_metrics(row, reference, restored, mask, elapsed)
                _save_sample(
                    output_dir, index, entry, reference, damaged, mask, restored, method
                )
            except (OSError, RuntimeError, TypeError, ValueError) as error:
                row["error"] = f"{type(error).__name__}: {error}"
            rows.append(row)
        _report_progress("Telea + Navier-Stokes", index, len(entries))

    for method, checkpoint_path in checkpoint_paths.items():
        progress_method = method.replace("tường", "wall")
        print(f"Starting {progress_method}", flush=True)
        digest = _checkpoint_sha256(checkpoint_path)
        first_reference, _, first_mask = _load_case(
            0, entries[0], dataset_dir, image_size, seed
        )
        warm_image, warm_mask = _make_model_input(first_reference, first_mask)
        try:
            with checkpoint_path.open("rb") as stream:
                model = torch.jit.load(stream, map_location=device_name).eval()
            with torch.inference_mode():
                model(warm_image.to(device_name), warm_mask.to(device_name))
        except (OSError, RuntimeError, ValueError) as error:
            raise RuntimeError(
                f"Không thể nạp hoặc khởi động checkpoint {method}: {error}"
            ) from error

        with torch.inference_mode():
            for index, entry in enumerate(entries):
                reference, damaged, mask = _load_case(
                    index, entry, dataset_dir, image_size, seed
                )
                row = _new_row(
                    entry,
                    seed + index,
                    image_size,
                    mask,
                    method,
                    digest,
                )
                image_tensor, mask_tensor = _make_model_input(reference, mask)
                try:
                    started = time.perf_counter()
                    prediction = model(
                        image_tensor.to(device_name), mask_tensor.to(device_name)
                    ).clamp(0, 1)[0]
                    elapsed = time.perf_counter() - started
                    restored = np.clip(
                        prediction.permute(1, 2, 0).cpu().numpy() * 255,
                        0,
                        255,
                    ).astype(np.uint8)
                    restored[mask == 0] = reference[mask == 0]
                    _add_metrics(row, reference, restored, mask, elapsed)
                    _save_sample(
                        output_dir,
                        index,
                        entry,
                        reference,
                        damaged,
                        mask,
                        restored,
                        method,
                    )
                except (OSError, RuntimeError, TypeError, ValueError) as error:
                    row["error"] = f"{type(error).__name__}: {error}"
                rows.append(row)
                _report_progress(progress_method, index, len(entries))
        del model
        if device_name == "cuda":
            torch.cuda.empty_cache()

    result_path = output_dir / "results.csv"
    summary_path = output_dir / "summary.csv"
    _write_csv(result_path, RESULT_COLUMNS, rows)
    summaries = _summarize(rows)
    summary_columns = tuple(summaries[0])
    _write_csv(summary_path, summary_columns, summaries)
    paired = {
        "baseline": "LaMa + 2.500 train",
        "comparisons": _paired_deltas(
            rows,
            "LaMa + 2.500 train",
            [
                "Telea",
                "Navier-Stokes",
                "LaMa pretrained",
                "LaMa + 2.500 + 150 tường",
            ],
        ),
        "interpretation": (
            "Telea and Navier-Stokes are fixed non-learning baselines. "
            "A confidence interval containing zero does not establish a reliable change."
        ),
    }
    (output_dir / "paired_deltas.json").write_text(
        json.dumps(paired, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    config = {
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset": "Open Images validation, held out from the Open Images train subset",
        "image_count": len(entries),
        "dataset_directory": str(dataset_dir.resolve()),
        "manifest_path": str(manifest_path.resolve()),
        "image_size": image_size,
        "resize_policy": "EXIF-corrected RGB; aspect-preserving center fit/crop to square",
        "mask_type": "deterministic brush",
        "seed": seed,
        "radius": radius,
        "device": device_name,
        "runtime_measurement": (
            "warm model-forward time only; checkpoint loading, preprocessing, "
            "metric calculation, and IOPaint CLI startup excluded"
        ),
        "algorithms": ["Telea", "Navier-Stokes"],
        "lama_checkpoints": {
            name: {
                "path": str(path.resolve()),
                "sha256": _checkpoint_sha256(path),
            }
            for name, path in checkpoint_paths.items()
        },
        "results_csv": result_path.name,
        "summary_csv": summary_path.name,
    }
    (output_dir / "experiment.json").write_text(
        json.dumps(config, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return output_dir


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET / "original")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_DATASET / "manifest.csv")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--pretrained-checkpoint", type=Path, default=DEFAULT_PRETRAINED)
    parser.add_argument("--checkpoint-2500", type=Path, default=DEFAULT_2500_CHECKPOINT)
    parser.add_argument("--checkpoint-wall", type=Path, default=DEFAULT_WALL_CHECKPOINT)
    parser.add_argument("--image-size", type=int, default=256)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--radius", type=int, default=3)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    args = parser.parse_args()
    output = run_scaled_benchmark(
        args.dataset,
        args.manifest,
        args.output,
        pretrained_checkpoint=args.pretrained_checkpoint,
        checkpoint_2500=args.checkpoint_2500,
        checkpoint_wall=args.checkpoint_wall,
        image_size=args.image_size,
        seed=args.seed,
        radius=args.radius,
        device_name=args.device,
    )
    print("Benchmark complete.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
