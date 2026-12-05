"""Collect a reproducible, attributed Openverse subset of clean wall images."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import random
import re
import shutil
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image, UnidentifiedImageError

ROOT = Path(__file__).resolve().parents[1]
DATASET_ROOT = ROOT / "dataset"
EXISTING_ROOT = DATASET_ROOT / "wall_photos_openverse_150" / "curated"
DEFAULT_OUTPUT = DATASET_ROOT / "wall_photos_openverse_extra_1000"
API_URL = "https://api.openverse.org/v1/images/"
QUERIES = (
    "painted wall texture",
    "plaster wall texture",
    "concrete wall texture",
    "brick wall texture",
    "stone wall texture",
    "interior wall",
    "exterior wall",
    "masonry wall",
    "wall surface",
    "ceramic wall tile",
)
LICENSES = {"cc0", "by", "by-sa"}
MAX_IMAGES_PER_CREATOR = 20
EXCLUDED_TERMS = {
    "broken",
    "crack",
    "cracked",
    "damage",
    "damaged",
    "decay",
    "graffiti",
    "hole",
    "mold",
    "mould",
    "peeling",
    "ruined",
    "ruins",
}
MANIFEST_COLUMNS = (
    "filename",
    "title",
    "creator",
    "creator_url",
    "license",
    "license_version",
    "license_url",
    "source_url",
    "download_url",
    "search_query",
    "width",
    "height",
    "sha256",
    "collection",
)
USER_AGENT = "Image-Inpainting-Project/1.0 (educational image dataset)"


def _read_manifest(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def _existing_metadata() -> tuple[set[str], set[str], set[str], set[str]]:
    all_rows = _read_manifest(EXISTING_ROOT / "manifest.csv")
    test_rows = _read_manifest(EXISTING_ROOT / "manifest_wall_test.csv")
    existing_urls: set[str] = set()
    existing_hashes: set[str] = set()
    for row in all_rows:
        existing_urls.update(
            value.strip()
            for value in (row.get("source_url", ""), row.get("download_url", ""))
            if value
        )
        if row.get("sha256"):
            existing_hashes.add(row["sha256"].strip().lower())
    test_creators = {
        row["creator"].strip().casefold()
        for row in test_rows
        if row.get("creator", "").strip()
    }
    test_sources = {
        row["source_url"].strip().casefold()
        for row in test_rows
        if row.get("source_url", "").strip()
    }
    return existing_urls, existing_hashes, test_creators, test_sources


def _request_json(url: str) -> dict[str, Any]:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            if error.code != 429 or attempt == 4:
                raise
            time.sleep(10 * (attempt + 1))
    raise RuntimeError(f"Openverse request failed: {url}")


def _is_candidate(
    item: dict[str, Any],
    query: str,
    *,
    existing_urls: set[str],
    test_creators: set[str],
    test_sources: set[str],
) -> bool:
    if item.get("license") not in LICENSES or item.get("mature"):
        return False
    title = str(item.get("title") or "").strip()
    creator = str(item.get("creator") or "").strip()
    source_url = str(item.get("foreign_landing_url") or "").strip()
    download_url = str(item.get("url") or "").strip()
    if not title or not creator or not source_url or not download_url:
        return False
    if source_url in existing_urls or download_url in existing_urls:
        return False
    if creator.casefold() in test_creators or source_url.casefold() in test_sources:
        return False
    try:
        width, height = int(item.get("width") or 0), int(item.get("height") or 0)
    except (TypeError, ValueError):
        return False
    if min(width, height) < 512 or max(width, height) / min(width, height) > 3.0:
        return False
    searchable = " ".join(
        [
            title,
            query,
            *(str(tag.get("name") or "") for tag in item.get("tags", [])),
        ]
    ).casefold()
    words = set(re.findall(r"[a-z]+", searchable))
    return not words.intersection(EXCLUDED_TERMS)


def _search_candidates(
    *,
    existing_urls: set[str],
    test_creators: set[str],
    test_sources: set[str],
) -> list[dict[str, Any]]:
    by_query: dict[str, list[dict[str, Any]]] = {query: [] for query in QUERIES}
    seen_ids: set[str] = set()
    request_count = 0
    for query in QUERIES:
        for page in range(1, 13):
            if request_count:
                time.sleep(3.1)
            parameters = urllib.parse.urlencode(
                {
                    "q": query,
                    "license": ",".join(sorted(LICENSES)),
                    "page_size": 20,
                    "page": page,
                }
            )
            response = _request_json(f"{API_URL}?{parameters}")
            request_count += 1
            results = response.get("results", [])
            if not results:
                break
            for item in results:
                item_id = str(item.get("id") or "")
                if not item_id or item_id in seen_ids:
                    continue
                if _is_candidate(
                    item,
                    query,
                    existing_urls=existing_urls,
                    test_creators=test_creators,
                    test_sources=test_sources,
                ):
                    item["_search_query"] = query
                    by_query[query].append(item)
                    seen_ids.add(item_id)
            if page >= int(response.get("page_count", page)):
                break
        print(
            f"Search complete: {query!r} -> {len(by_query[query])} candidates",
            flush=True,
        )

    ordered: list[dict[str, Any]] = []
    max_length = max((len(items) for items in by_query.values()), default=0)
    for index in range(max_length):
        for query in QUERIES:
            if index < len(by_query[query]):
                ordered.append(by_query[query][index])
    return ordered


def _download_one(
    index: int,
    item: dict[str, Any],
    staging_dir: Path,
) -> tuple[int, dict[str, Any] | None]:
    request = urllib.request.Request(
        str(item["url"]),
        headers={"User-Agent": USER_AGENT},
    )
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            data = response.read(20 * 1024 * 1024 + 1)
        if len(data) > 20 * 1024 * 1024:
            return index, None
        with Image.open(io.BytesIO(data)) as image:
            image.verify()
        with Image.open(io.BytesIO(data)) as image:
            width, height = image.size
            image_format = image.format
        if min(width, height) < 512 or image_format not in {
            "JPEG",
            "PNG",
            "WEBP",
            "TIFF",
        }:
            return index, None
        digest = hashlib.sha256(data).hexdigest()
        extension = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp", "TIFF": ".tif"}[
            image_format
        ]
        path = staging_dir / f"{index:06d}{extension}"
        path.write_bytes(data)
        return index, {
            "item": item,
            "path": path,
            "sha256": digest,
            "width": width,
            "height": height,
        }
    except (OSError, TimeoutError, urllib.error.URLError, UnidentifiedImageError):
        return index, None


def collect_dataset(
    output_dir: Path,
    *,
    count: int = 1000,
    workers: int = 8,
    seed: int = 2026,
) -> Path:
    if count <= 0 or workers <= 0:
        raise ValueError("count and workers must be positive.")
    if output_dir.exists():
        raise FileExistsError(f"Output directory already exists: {output_dir}")
    existing_urls, existing_hashes, test_creators, test_sources = _existing_metadata()
    candidates = _search_candidates(
        existing_urls=existing_urls,
        test_creators=test_creators,
        test_sources=test_sources,
    )
    random.Random(seed).shuffle(candidates)
    diverse_candidates: list[dict[str, Any]] = []
    creator_counts: Counter[str] = Counter()
    for item in candidates:
        creator = str(item.get("creator") or "").strip().casefold()
        if creator_counts[creator] >= MAX_IMAGES_PER_CREATOR:
            continue
        creator_counts[creator] += 1
        diverse_candidates.append(item)
    candidates = diverse_candidates
    if len(candidates) < count:
        raise RuntimeError(
            f"Found only {len(candidates)} eligible candidates; need {count}. "
            f"Creator diversity is capped at {MAX_IMAGES_PER_CREATOR} images each. "
            "No dataset files were written."
        )

    output_dir.parent.mkdir(parents=True, exist_ok=True)
    downloaded: list[dict[str, Any]] = []
    accepted_hashes = set(existing_hashes)
    failures = 0
    with tempfile.TemporaryDirectory(
        prefix="wall-openverse-download-",
        dir=output_dir.parent,
    ) as temporary:
        staging_dir = Path(temporary)
        cursor = 0
        while cursor < len(candidates) and len(downloaded) < count:
            batch = candidates[cursor : cursor + 80]
            start_index = cursor
            cursor += len(batch)
            results: dict[int, dict[str, Any] | None] = {}
            with ThreadPoolExecutor(max_workers=workers) as executor:
                futures = {
                    executor.submit(
                        _download_one,
                        start_index + offset,
                        item,
                        staging_dir,
                    ): start_index + offset
                    for offset, item in enumerate(batch)
                }
                for future in as_completed(futures):
                    index, result = future.result()
                    results[index] = result
            for index in sorted(results):
                result = results[index]
                if result is None or result["sha256"] in accepted_hashes:
                    failures += 1
                    continue
                accepted_hashes.add(result["sha256"])
                downloaded.append(result)
                if len(downloaded) == count:
                    break
            print(
                f"Downloaded and verified {len(downloaded)}/{count} images",
                flush=True,
            )
        if len(downloaded) != count:
            raise RuntimeError(
                f"Downloaded {len(downloaded)}/{count} unique valid images "
                f"from {len(candidates)} candidates."
            )

        output_dir.mkdir(parents=True, exist_ok=False)
        images_dir = output_dir / "original"
        images_dir.mkdir()
        manifest: list[dict[str, str]] = []
        license_counts: Counter[str] = Counter()
        creator_counts: Counter[str] = Counter()
        query_counts: Counter[str] = Counter()
        for number, result in enumerate(downloaded, start=1):
            item = result["item"]
            filename = f"wall_extra_{number:04d}{result['path'].suffix}"
            shutil.copyfile(result["path"], images_dir / filename)
            license_slug = str(item["license"])
            creator = str(item["creator"]).strip()
            query = str(item["_search_query"])
            manifest.append(
                {
                    "filename": filename,
                    "title": str(item.get("title") or "").strip(),
                    "creator": creator,
                    "creator_url": str(item.get("creator_url") or ""),
                    "license": license_slug,
                    "license_version": str(item.get("license_version") or ""),
                    "license_url": str(item.get("license_url") or ""),
                    "source_url": str(item["foreign_landing_url"]),
                    "download_url": str(item["url"]),
                    "search_query": query,
                    "width": str(result["width"]),
                    "height": str(result["height"]),
                    "sha256": result["sha256"],
                    "collection": "Openverse candidate collection; not personally photographed",
                }
            )
            license_counts[license_slug] += 1
            creator_counts[creator.casefold()] += 1
            query_counts[query] += 1

        with (output_dir / "manifest.csv").open(
            "w", encoding="utf-8-sig", newline=""
        ) as stream:
            writer = csv.DictWriter(stream, fieldnames=MANIFEST_COLUMNS)
            writer.writeheader()
            writer.writerows(manifest)

        report = {
            "dataset": "Additional wall images discovered through Openverse",
            "image_count": len(manifest),
            "unique_sha256": len({row["sha256"] for row in manifest}),
            "unique_creators": len(creator_counts),
            "licenses": dict(sorted(license_counts.items())),
            "search_query_counts": dict(sorted(query_counts.items())),
            "search_queries": list(QUERIES),
            "license_filter": sorted(LICENSES),
            "excluded_test_creators": len(test_creators),
            "excluded_or_failed_candidates": failures,
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "preprocessing": (
                "Images downloaded without synthetic masks or enhancement. "
                "Use clean-looking images as targets and generate masks during training."
            ),
            "provenance": (
                "Images are collected online, not personally photographed. "
                "Verify each original source and comply with its license; "
                "creator, license, and source URLs are recorded in manifest.csv."
            ),
            "manual_review_required": (
                "Review full-resolution images for actual wall content, damage, "
                "duplicates, and suitability before training."
            ),
        }
        (output_dir / "collection_report.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    print(f"Dataset: {output_dir}", flush=True)
    print(f"Manifest: {output_dir / 'manifest.csv'}", flush=True)
    return output_dir


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, default=1000)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    result = collect_dataset(
        args.output,
        count=args.count,
        workers=args.workers,
        seed=args.seed,
    )
    print(f"Collected dataset at {result}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
