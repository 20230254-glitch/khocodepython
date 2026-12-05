"""Download a reproducible, attributed subset of Open Images validation images."""

from __future__ import annotations

import argparse
import csv
import io
import json
import random
import sys
import tempfile
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import TextIO

from PIL import Image, UnidentifiedImageError

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "dataset" / "open_images_500"
METADATA_URL = (
    "https://storage.googleapis.com/openimages/2018_04/validation/"
    "validation-images-with-rotation.csv"
)
IMAGE_BASE_URL = "https://open-images-dataset.s3.amazonaws.com/validation"
CC_BY_2_LICENSE = "https://creativecommons.org/licenses/by/2.0/"
MANIFEST_COLUMNS = ("filename", "source", "source_url", "license", "notes")
USER_AGENT = "Image-Inpainting-Project/1.0"
DOWNLOAD_BATCH_SIZE = 32


def load_metadata(metadata_stream: TextIO) -> list[dict[str, str]]:
    reader = csv.DictReader(metadata_stream)
    required = {
        "ImageID",
        "Subset",
        "OriginalLandingURL",
        "License",
        "Author",
        "Title",
        "OriginalURL",
    }
    if reader.fieldnames is None or not required.issubset(reader.fieldnames):
        raise ValueError("Metadata Open Images thiếu các cột nguồn/giấy phép cần thiết.")

    entries = [
        {key: (value or "").strip() for key, value in row.items() if key is not None}
        for row in reader
        if row.get("Subset") == "validation"
        and row.get("License") == CC_BY_2_LICENSE
        and row.get("OriginalLandingURL")
        and row.get("OriginalURL")
        and row.get("Author")
    ]
    if not entries:
        raise ValueError("Metadata không có ảnh validation với giấy phép CC BY 2.0.")
    return entries


def select_candidates(
    entries: list[dict[str, str]], seed: int
) -> list[dict[str, str]]:
    """Return all eligible entries in a stable pseudo-random order."""
    ordered = sorted(entries, key=lambda entry: entry["ImageID"])
    random.Random(seed).shuffle(ordered)
    return ordered


def manifest_record(entry: dict[str, str]) -> dict[str, str]:
    image_id = entry["ImageID"]
    return {
        "filename": f"{image_id}.jpg",
        "source": f"Open Images validation (ImageID={image_id})",
        "source_url": entry["OriginalLandingURL"],
        "license": entry["License"],
        "notes": (
            f"Author={entry['Author']}; Title={entry.get('Title', '')}; "
            f"OriginalURL={entry['OriginalURL']}; "
            f"Metadata={METADATA_URL}; ImageID={image_id}"
        ),
    }


def _download_one(
    entry: dict[str, str], images_dir: Path, timeout: float
) -> tuple[dict[str, str], str | None]:
    image_id = entry["ImageID"]
    image_url = f"{IMAGE_BASE_URL}/{image_id}.jpg"
    destination = images_dir / f"{image_id}.jpg"
    temporary = images_dir / f"{image_id}.jpg.part"
    request = urllib.request.Request(
        image_url,
        headers={"User-Agent": USER_AGENT},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            image_bytes = response.read()
        with Image.open(io.BytesIO(image_bytes)) as image:
            image.verify()
        temporary.write_bytes(image_bytes)
        temporary.replace(destination)
    except (
        OSError,
        TimeoutError,
        urllib.error.URLError,
        UnidentifiedImageError,
        ValueError,
    ) as error:
        temporary.unlink(missing_ok=True)
        return entry, f"{type(error).__name__}: {error}"
    return entry, None


def download_subset(
    output_dir: Path,
    *,
    count: int = 500,
    seed: int = 2026,
    workers: int = 4,
    timeout: float = 30,
) -> tuple[Path, Path]:
    if isinstance(count, bool) or not isinstance(count, int) or count <= 0:
        raise ValueError("count phải là số nguyên dương.")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed phải là số nguyên.")
    if isinstance(workers, bool) or not isinstance(workers, int) or not 1 <= workers <= 16:
        raise ValueError("workers phải là số nguyên từ 1 đến 16.")
    if timeout <= 0:
        raise ValueError("timeout phải lớn hơn 0.")
    if output_dir.exists():
        raise FileExistsError(
            f"Thư mục đầu ra đã tồn tại: {output_dir}. "
            "Hãy chọn thư mục đầu ra mới."
        )
    output_dir.parent.mkdir(parents=True, exist_ok=True)

    metadata_request = urllib.request.Request(
        METADATA_URL,
        headers={"User-Agent": USER_AGENT},
    )
    with urllib.request.urlopen(metadata_request, timeout=timeout) as response:
        metadata_text = io.TextIOWrapper(response, encoding="utf-8-sig", newline="")
        candidates = select_candidates(load_metadata(metadata_text), seed)
    if len(candidates) < count:
        raise ValueError(
            f"Chỉ tìm thấy {len(candidates)} ảnh đủ điều kiện; cần {count}."
        )

    failures: list[str] = []
    with tempfile.TemporaryDirectory(
        prefix="open-images-",
        dir=output_dir.parent,
    ) as staging_name:
        staging_dir = Path(staging_name)
        images_dir = staging_dir / "original"
        images_dir.mkdir()
        downloaded: list[dict[str, str]] = []
        cursor = 0

        while len(downloaded) < count and cursor < len(candidates):
            batch_size = min(DOWNLOAD_BATCH_SIZE, count - len(downloaded))
            batch = candidates[cursor : cursor + batch_size]
            cursor += len(batch)
            results: dict[int, tuple[dict[str, str], str | None]] = {}
            with ThreadPoolExecutor(max_workers=workers) as executor:
                futures = {
                    executor.submit(_download_one, entry, images_dir, timeout): index
                    for index, entry in enumerate(batch)
                }
                for future in as_completed(futures):
                    results[futures[future]] = future.result()

            for index in range(len(batch)):
                entry, error = results[index]
                if error is None:
                    downloaded.append(entry)
                else:
                    failures.append(f"{entry['ImageID']}: {error}")
            print(f"Downloaded {len(downloaded)}/{count} images.", flush=True)

        if len(downloaded) != count:
            failure_detail = "\n".join(failures[:10])
            raise RuntimeError(
                f"Chỉ tải được {len(downloaded)}/{count} ảnh. "
                f"Lỗi tải ghi nhận: {len(failures)}."
                + (f"\n{failure_detail}" if failure_detail else "")
            )

        records = sorted(
            (manifest_record(entry) for entry in downloaded),
            key=lambda record: record["filename"],
        )
        manifest_path = staging_dir / "manifest.csv"
        with manifest_path.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=MANIFEST_COLUMNS)
            writer.writeheader()
            writer.writerows(records)

        info_path = staging_dir / "dataset_info.json"
        info_path.write_text(
            json.dumps(
                {
                    "dataset": "Open Images validation subset",
                    "metadata_url": METADATA_URL,
                    "image_download_base": IMAGE_BASE_URL,
                    "license_filter": CC_BY_2_LICENSE,
                    "image_count": count,
                    "selection_seed": seed,
                    "downloaded_at_utc": datetime.now(timezone.utc).isoformat(),
                    "attribution": (
                        "Per-image author, title, source page, and license are recorded "
                        "in manifest.csv. Credit the original creator when reusing images."
                    ),
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        staging_dir.replace(output_dir)

    images_dir = output_dir / "original"
    manifest_path = output_dir / "manifest.csv"
    if failures:
        print(
            f"Skipped {len(failures)} unavailable images and used later candidates.",
            file=sys.stderr,
        )
    return images_dir, manifest_path


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")

    parser = argparse.ArgumentParser(
        description=(
            "Download an Open Images validation subset with CC BY 2.0 provenance."
        )
    )
    parser.add_argument("--count", type=int, default=500)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--timeout", type=float, default=30)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    images_dir, manifest_path = download_subset(
        args.output,
        count=args.count,
        seed=args.seed,
        workers=args.workers,
        timeout=args.timeout,
    )
    print(f"Ảnh sạch: {images_dir}")
    print(f"Manifest: {manifest_path}")
    print(
        f"Benchmark: python -m evaluation.benchmark --dataset \"{images_dir}\" "
        f"--manifest \"{manifest_path}\" --output results/open_images_500 "
        "--max-dimension 256 --masks brush --device cpu"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
