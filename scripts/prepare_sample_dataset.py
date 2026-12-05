"""Export named scikit-image sample images with explicit provenance metadata."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

import numpy as np
from PIL import Image
from skimage import data, __version__ as skimage_version

ROOT = Path(__file__).resolve().parents[1]
DATASET_DIR = ROOT / "dataset" / "original"
MANIFEST_PATH = ROOT / "dataset" / "manifest.csv"
SAMPLE_NAMES = ("astronaut", "camera", "chelsea", "coins", "coffee", "rocket")
SOURCE_URL = "https://scikit-image.org/docs/stable/api/skimage.data.html"
MANIFEST_COLUMNS = ("filename", "source", "source_url", "license", "notes")


def export_sample_dataset(force: bool = False) -> list[dict[str, str]]:
    """Write six local scikit-image examples and a provenance manifest."""
    DATASET_DIR.mkdir(parents=True, exist_ok=True)
    if MANIFEST_PATH.exists() and not force:
        raise FileExistsError(
            f"{MANIFEST_PATH} đã tồn tại. Dùng --force để ghi đè manifest."
        )

    records: list[dict[str, str]] = []
    for name in SAMPLE_NAMES:
        filename = f"{name}.png"
        destination = DATASET_DIR / filename
        if destination.exists() and not force:
            raise FileExistsError(
                f"{destination} đã tồn tại. Dùng --force để ghi đè ảnh mẫu."
            )
        image = np.asarray(getattr(data, name)())
        if image.dtype != np.uint8 or image.ndim not in (2, 3):
            raise TypeError(
                f"Ảnh mẫu {name} có định dạng không hỗ trợ: "
                f"shape={image.shape}, dtype={image.dtype}."
            )
        if image.ndim == 3 and image.shape[2] not in (3, 4):
            raise ValueError(f"Ảnh mẫu màu {name} không có 3 hoặc 4 kênh.")
        if image.ndim == 3 and image.shape[2] == 4:
            image = image[:, :, :3]
        Image.fromarray(image).save(destination, format="PNG")
        records.append(
            {
                "filename": filename,
                "source": f"scikit-image {skimage_version}: skimage.data.{name}()",
                "source_url": SOURCE_URL,
                "license": "See original image source; verify terms before redistribution.",
                "notes": (
                    "Bundled sample exposed by scikit-image; package license does "
                    "not automatically establish the original image license."
                ),
            }
        )

    with MANIFEST_PATH.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=MANIFEST_COLUMNS)
        writer.writeheader()
        writer.writerows(records)
    return records


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Tạo ảnh mẫu cục bộ từ scikit-image và ghi nguồn vào manifest."
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Ghi đè ảnh mẫu / manifest cùng tên đã tồn tại.",
    )
    args = parser.parse_args()
    records = export_sample_dataset(force=args.force)
    print(f"Đã tạo {len(records)} ảnh tại: {DATASET_DIR}")
    print(f"Manifest nguồn dữ liệu: {MANIFEST_PATH}")
    print("Kiểm tra điều khoản của từng ảnh trước khi công bố hoặc phân phối lại.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
