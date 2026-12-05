"""Small, reproducible supervised fine-tuning pilot for the cached LaMa model."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import random
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import torch
from PIL import Image, ImageDraw, ImageOps

from evaluation.metrics import compute_quality_metrics

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CHECKPOINT = (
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
DEFAULT_IMAGE_DIR = ROOT / "dataset" / "open_images_train_2500" / "original"
DEFAULT_MANIFEST = ROOT / "dataset" / "open_images_train_2500" / "manifest.csv"


def read_manifest(manifest_path: Path, image_dir: Path) -> list[dict[str, str]]:
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Không tìm thấy manifest: {manifest_path}")
    if not image_dir.is_dir():
        raise FileNotFoundError(f"Không tìm thấy thư mục ảnh: {image_dir}")

    with manifest_path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames is None or "filename" not in reader.fieldnames:
            raise ValueError("Manifest phải có cột filename.")
        entries = [
            {"filename": (row.get("filename") or "").strip()}
            for row in reader
        ]
    if len(entries) < 2:
        raise ValueError("Manifest cần ít nhất hai ảnh để chia train/validation.")

    seen: set[str] = set()
    for entry in entries:
        filename = entry["filename"]
        if not filename or Path(filename).name != filename or filename in seen:
            raise ValueError(f"Tên ảnh trong manifest không hợp lệ hoặc trùng: {filename!r}.")
        seen.add(filename)
        if not (image_dir / filename).is_file():
            raise FileNotFoundError(f"Không tìm thấy ảnh: {image_dir / filename}")
    return entries


def split_entries(
    entries: list[dict[str, str]],
    *,
    limit: int,
    validation_fraction: float,
    seed: int,
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    if limit < 2:
        raise ValueError("limit phải ít nhất là 2 để giữ riêng validation.")
    if not 0 < validation_fraction < 1:
        raise ValueError("validation_fraction phải nằm giữa 0 và 1.")
    selected = list(entries)
    random.Random(seed).shuffle(selected)
    selected = selected[: min(limit, len(selected))]
    validation_count = max(1, round(len(selected) * validation_fraction))
    validation_count = min(validation_count, len(selected) - 1)
    return selected[validation_count:], selected[:validation_count]


def make_mask(size: int, randomizer: random.Random) -> np.ndarray:
    if size < 32 or size % 8:
        raise ValueError("image_size phải >= 32 và chia hết cho 8.")
    mask = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(mask)
    style = randomizer.choice(("brush", "rectangle", "mixed"))
    if style in {"rectangle", "mixed"}:
        rect_width = randomizer.randint(max(8, size // 6), max(9, size * 2 // 5))
        rect_height = randomizer.randint(max(8, size // 6), max(9, size * 2 // 5))
        left = randomizer.randint(0, size - rect_width)
        top = randomizer.randint(0, size - rect_height)
        draw.rectangle(
            (left, top, left + rect_width - 1, top + rect_height - 1),
            fill=255,
        )
    if style in {"brush", "mixed"}:
        width = randomizer.randint(max(2, size // 32), max(3, size // 12))
        points = [
            (randomizer.randrange(size), randomizer.randrange(size))
            for _ in range(randomizer.randint(2, 4))
        ]
        draw.line(points, fill=255, width=width, joint="curve")
        radius = width // 2
        for x, y in (points[0], points[-1]):
            draw.ellipse(
                (x - radius, y - radius, x + radius, y + radius),
                fill=255,
            )
    result = np.asarray(mask, dtype=np.uint8).copy()
    if not np.any(result):
        raise RuntimeError("Không tạo được mask huấn luyện.")
    return result


def _load_sample(
    entry: dict[str, str],
    image_dir: Path,
    size: int,
    randomizer: random.Random,
    *,
    training: bool,
) -> tuple[torch.Tensor, torch.Tensor, np.ndarray]:
    path = image_dir / entry["filename"]
    try:
        with Image.open(path) as source:
            image = ImageOps.exif_transpose(source).convert("RGB")
            if training:
                scale = max(size / image.width, size / image.height)
                dimensions = (
                    max(size, round(image.width * scale)),
                    max(size, round(image.height * scale)),
                )
                image = image.resize(dimensions, Image.Resampling.LANCZOS)
                left = randomizer.randint(0, image.width - size)
                top = randomizer.randint(0, image.height - size)
                image = image.crop((left, top, left + size, top + size))
                if randomizer.random() < 0.5:
                    image = ImageOps.mirror(image)
            else:
                image = ImageOps.fit(
                    image,
                    (size, size),
                    method=Image.Resampling.LANCZOS,
                    centering=(0.5, 0.5),
                )
    except OSError as error:
        raise ValueError(f"Không thể đọc ảnh {path}: {error}") from error

    target = np.asarray(image, dtype=np.uint8).copy()
    mask_array = make_mask(size, randomizer)
    image_tensor = torch.from_numpy(
        (target.astype(np.float32) / 255.0).transpose(2, 0, 1).copy()
    ).unsqueeze(0)
    mask_tensor = torch.from_numpy(
        (mask_array[None, None, :, :] > 0).astype(np.float32)
    )
    return image_tensor, mask_tensor, mask_array


def _masked_l1(prediction: torch.Tensor, target: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:
    expanded_mask = mask.expand_as(target)
    return ((prediction - target).abs() * expanded_mask).sum() / expanded_mask.sum().clamp_min(1)


def _evaluate(
    model: torch.nn.Module,
    entries: list[dict[str, str]],
    image_dir: Path,
    size: int,
    seed: int,
) -> tuple[list[dict[str, Any]], tuple[np.ndarray, np.ndarray, np.ndarray]]:
    model.eval()
    rows: list[dict[str, Any]] = []
    sample: tuple[np.ndarray, np.ndarray, np.ndarray] | None = None
    with torch.inference_mode():
        for index, entry in enumerate(entries):
            image, mask, mask_array = _load_sample(
                entry,
                image_dir,
                size,
                random.Random(seed + index),
                training=False,
            )
            prediction = model(image, mask).clamp(0, 1)[0]
            reference = np.clip(
                image[0].permute(1, 2, 0).cpu().numpy() * 255,
                0,
                255,
            ).astype(np.uint8)
            restored = np.clip(
                prediction.permute(1, 2, 0).cpu().numpy() * 255,
                0,
                255,
            ).astype(np.uint8)
            metrics = compute_quality_metrics(
                reference,
                restored,
                mask_array,
            )
            rows.append(
                {
                    "filename": entry["filename"],
                    "masked_psnr_db": metrics.masked_psnr_db,
                    "masked_ssim": metrics.masked_ssim,
                }
            )
            if sample is None:
                sample = (reference, mask_array, restored)
    if sample is None:
        raise ValueError("Tập validation không được rỗng.")
    return rows, sample


def _mean_metrics(rows: list[dict[str, Any]]) -> dict[str, float]:
    return {
        "masked_psnr_db": float(np.mean([row["masked_psnr_db"] for row in rows])),
        "masked_ssim": float(np.mean([row["masked_ssim"] for row in rows])),
    }


def _is_better_checkpoint(
    candidate: dict[str, float],
    current_best: dict[str, float] | None,
) -> bool:
    return current_best is None or candidate["masked_psnr_db"] > current_best[
        "masked_psnr_db"
    ]


def _save_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        raise ValueError(f"Không có dữ liệu để ghi {path}.")
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def fine_tune(
    *,
    checkpoint: Path,
    image_dir: Path,
    manifest: Path,
    output_dir: Path,
    limit: int = 64,
    epochs: int = 1,
    image_size: int = 64,
    batch_size: int = 1,
    validation_fraction: float = 0.25,
    learning_rate: float = 1e-5,
    seed: int = 2026,
    device_name: str = "auto",
) -> Path:
    if not checkpoint.is_file():
        raise FileNotFoundError(f"Không tìm thấy checkpoint: {checkpoint}")
    if epochs <= 0 or batch_size <= 0 or learning_rate <= 0:
        raise ValueError("epochs, batch_size và learning_rate phải dương.")
    if image_size < 32 or image_size % 8:
        raise ValueError("image_size phải >= 32 và chia hết cho 8.")
    if device_name not in {"auto", "cpu", "cuda"}:
        raise ValueError("device phải là auto, cpu hoặc cuda.")
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError(f"Thư mục kết quả không rỗng: {output_dir}")
    if device_name == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("Đã chọn CUDA nhưng PyTorch không phát hiện GPU tương thích.")
    device = torch.device(
        "cuda" if device_name == "auto" and torch.cuda.is_available()
        else "cpu" if device_name == "auto"
        else device_name
    )

    entries = read_manifest(manifest, image_dir)
    train_entries, validation_entries = split_entries(
        entries,
        limit=limit,
        validation_fraction=validation_fraction,
        seed=seed,
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    with checkpoint.open("rb") as checkpoint_stream:
        model = torch.jit.load(checkpoint_stream, map_location=device)
    model.train()
    parameters = list(model.parameters())
    if not parameters:
        raise ValueError("Checkpoint LaMa không có tham số để fine-tune.")
    initial_parameters = {
        name: parameter.detach().cpu().clone()
        for name, parameter in model.named_parameters()
    }
    optimizer = torch.optim.Adam(parameters, lr=learning_rate)

    before_rows, before_sample = _evaluate(
        model, validation_entries, image_dir, image_size, seed + 1_000_003
    )
    history: list[dict[str, Any]] = []
    started = time.perf_counter()
    best_validation_metrics: dict[str, float] | None = None
    best_epoch = 0
    output_checkpoint = output_dir / "lama_finetuned.pt"
    for epoch in range(epochs):
        model.train()
        losses: list[float] = []
        order = list(range(len(train_entries)))
        random.Random(seed + epoch).shuffle(order)
        for batch_start in range(0, len(order), batch_size):
            batch_indices = order[batch_start : batch_start + batch_size]
            batch_images: list[torch.Tensor] = []
            batch_masks: list[torch.Tensor] = []
            for index in batch_indices:
                sample_seed = seed + epoch * len(train_entries) + index
                image, mask, _ = _load_sample(
                    train_entries[index],
                    image_dir,
                    image_size,
                    random.Random(sample_seed),
                    training=True,
                )
                batch_images.append(image)
                batch_masks.append(mask)
            images = torch.cat(batch_images).to(device)
            masks = torch.cat(batch_masks).to(device)
            optimizer.zero_grad(set_to_none=True)
            prediction = model(images, masks)
            loss = _masked_l1(prediction, images, masks)
            if not torch.isfinite(loss):
                raise RuntimeError(f"Loss không hữu hạn tại epoch {epoch + 1}.")
            loss.backward()
            optimizer.step()
            losses.append(float(loss.detach().cpu()))
        validation_rows, _ = _evaluate(
            model,
            validation_entries,
            image_dir,
            image_size,
            seed + 1_000_003,
        )
        validation_metrics = _mean_metrics(validation_rows)
        history_entry = {
            "epoch": epoch + 1,
            "train_masked_l1": float(np.mean(losses)),
            "validation_masked_psnr_db": validation_metrics["masked_psnr_db"],
            "validation_masked_ssim": validation_metrics["masked_ssim"],
            "selected_best": False,
            "seconds": time.perf_counter() - started,
        }
        if _is_better_checkpoint(validation_metrics, best_validation_metrics):
            for previous_entry in history:
                previous_entry["selected_best"] = False
            best_validation_metrics = validation_metrics
            best_epoch = epoch + 1
            history_entry["selected_best"] = True
            model.eval()
            with output_checkpoint.open("wb") as checkpoint_stream:
                torch.jit.save(model, checkpoint_stream)
        history.append(history_entry)

    if best_validation_metrics is None:
        raise RuntimeError("Không có checkpoint nào đạt validation hợp lệ.")
    with output_checkpoint.open("rb") as checkpoint_stream:
        model = torch.jit.load(checkpoint_stream, map_location=device).eval()
    after_rows, after_sample = _evaluate(
        model, validation_entries, image_dir, image_size, seed + 1_000_003
    )
    with output_checkpoint.open("rb") as checkpoint_stream:
        reloaded = torch.jit.load(checkpoint_stream, map_location=device).eval()
    reloaded_rows, _ = _evaluate(
        reloaded, validation_entries, image_dir, image_size, seed + 1_000_003
    )

    parameter_changes = []
    total_squared_delta = 0.0
    changed_count = 0
    for name, parameter in model.named_parameters():
        initial = initial_parameters[name]
        current = parameter.detach().cpu()
        delta = float(torch.linalg.vector_norm(current - initial))
        total_squared_delta += delta * delta
        changed = not torch.equal(current, initial)
        changed_count += int(changed)
        parameter_changes.append(
            {"parameter": name, "l2_delta": delta, "changed": changed}
        )

    _save_csv(output_dir / "training_history.csv", history)
    _save_csv(output_dir / "validation_before.csv", before_rows)
    _save_csv(output_dir / "validation_after.csv", after_rows)
    _save_csv(output_dir / "weight_changes.csv", parameter_changes)
    for name, sample in (("before", before_sample), ("after", after_sample)):
        sample_dir = output_dir / "samples" / name
        sample_dir.mkdir(parents=True, exist_ok=True)
        reference, mask_array, restored = sample
        Image.fromarray(reference).save(sample_dir / "reference.png")
        Image.fromarray(mask_array).save(sample_dir / "mask.png")
        Image.fromarray(restored).save(sample_dir / "restored.png")

    summary = {
        "source_checkpoint": str(checkpoint.resolve()),
        "source_checkpoint_sha256": hashlib.sha256(checkpoint.read_bytes()).hexdigest(),
        "device": str(device),
        "training_images": len(train_entries),
        "validation_images": len(validation_entries),
        "image_size": image_size,
        "epochs": epochs,
        "batch_size": batch_size,
        "learning_rate": learning_rate,
        "loss": "masked L1 on the TorchScript LaMa generator output",
        "before": _mean_metrics(before_rows),
        "after": _mean_metrics(after_rows),
        "reloaded_after": _mean_metrics(reloaded_rows),
        "best_epoch": best_epoch,
        "best_selection_metric": "masked_psnr_db",
        "best_validation": best_validation_metrics,
        "trainable_parameter_tensors": len(parameters),
        "changed_parameter_tensors": changed_count,
        "total_parameter_l2_delta": math.sqrt(total_squared_delta),
        "elapsed_seconds": time.perf_counter() - started,
        "output_checkpoint": str(output_checkpoint.resolve()),
    }
    (output_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return output_checkpoint


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, default=DEFAULT_CHECKPOINT)
    parser.add_argument("--image-dir", type=Path, default=DEFAULT_IMAGE_DIR)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=ROOT / "results" / "lama_finetune_pilot",
    )
    parser.add_argument("--limit", type=int, default=64)
    parser.add_argument("--epochs", type=int, default=1)
    parser.add_argument("--image-size", type=int, default=64)
    parser.add_argument("--batch-size", type=int, default=1)
    parser.add_argument("--validation-fraction", type=float, default=0.25)
    parser.add_argument("--learning-rate", type=float, default=1e-5)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto")
    args = parser.parse_args()
    output = fine_tune(
        checkpoint=args.checkpoint,
        image_dir=args.image_dir,
        manifest=args.manifest,
        output_dir=args.output_dir,
        limit=args.limit,
        epochs=args.epochs,
        image_size=args.image_size,
        batch_size=args.batch_size,
        validation_fraction=args.validation_fraction,
        learning_rate=args.learning_rate,
        seed=args.seed,
        device_name=args.device,
    )
    print(f"Fine-tuned checkpoint saved: {output}")
    print(f"Summary: {args.output_dir / 'summary.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
