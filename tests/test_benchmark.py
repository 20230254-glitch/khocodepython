import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

from evaluation.benchmark import (
    make_mask,
    read_dataset_manifest,
    run_benchmark,
)
from evaluation.comparison import AlgorithmComparison
from evaluation.metrics import compute_quality_metrics


class BenchmarkMaskTests(unittest.TestCase):
    def test_rectangle_mask_is_binary_and_deterministic(self) -> None:
        first = make_mask((80, 120), "rectangle", seed=3)
        second = make_mask((80, 120), "rectangle", seed=900)

        np.testing.assert_array_equal(first, second)
        self.assertEqual(set(np.unique(first)), {0, 255})
        self.assertGreater(np.count_nonzero(first), 0)

    def test_brush_mask_is_binary_and_seeded(self) -> None:
        first = make_mask((80, 120), "brush", seed=3)
        second = make_mask((80, 120), "brush", seed=3)
        different = make_mask((80, 120), "brush", seed=4)

        np.testing.assert_array_equal(first, second)
        self.assertEqual(set(np.unique(first)), {0, 255})
        self.assertFalse(np.array_equal(first, different))

    def test_rejects_small_images_and_unknown_mask_types(self) -> None:
        with self.assertRaises(ValueError):
            make_mask((8, 24), "rectangle", seed=1)
        with self.assertRaises(ValueError):
            make_mask((24, 24), "ellipse", seed=1)


class DatasetManifestTests(unittest.TestCase):
    def test_manifest_records_source_and_resolves_local_image(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            image_path = root / "clean.png"
            Image.fromarray(np.zeros((24, 24), dtype=np.uint8)).save(image_path)
            manifest = root / "manifest.csv"
            manifest.write_text(
                "filename,source,source_url,license,notes\n"
                "clean.png,Local sample,https://example.test,CC0,Test\n",
                encoding="utf-8",
            )

            entries = read_dataset_manifest(manifest, root)

        self.assertEqual(entries[0]["source"], "Local sample")
        self.assertEqual(entries[0]["license"], "CC0")

    def test_manifest_rejects_missing_provenance(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "clean.png").write_bytes(b"placeholder")
            manifest = root / "manifest.csv"
            manifest.write_text(
                "filename,source,source_url,license\nclean.png,,https://example.test,CC0\n",
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValueError, "chưa ghi nguồn"):
                read_dataset_manifest(manifest, root)

    def test_manifest_rejects_path_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest = root / "manifest.csv"
            manifest.write_text(
                "filename,source,source_url,license\n"
                "../outside.png,Local sample,https://example.test,CC0\n",
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValueError, "tên file"):
                read_dataset_manifest(manifest, root)


class BenchmarkExecutionTests(unittest.TestCase):
    def test_runs_cases_and_writes_provenance_metrics_and_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            dataset = root / "original"
            dataset.mkdir()
            clean_rgb = np.zeros((64, 80, 3), dtype=np.uint8)
            clean_rgb[:, :, 0] = np.arange(80, dtype=np.uint8)
            clean_path = dataset / "sample.png"
            Image.fromarray(clean_rgb).save(clean_path)
            manifest = root / "manifest.csv"
            manifest.write_text(
                "filename,source,source_url,license,notes\n"
                "sample.png,Test data,https://example.test,CC0,Controlled\n",
                encoding="utf-8",
            )
            output = root / "run"

            def fake_compare(image, mask, reference, radius, device, methods):
                self.assertEqual(image.shape, reference.shape)
                self.assertEqual(mask.shape, image.shape[:2])
                self.assertEqual(radius, 3)
                self.assertEqual(device, "auto")
                self.assertEqual(methods, ("Telea",))
                metrics = compute_quality_metrics(reference, reference, mask)
                return [
                    AlgorithmComparison(
                        method="Telea",
                        seconds=0.25,
                        image=reference.copy(),
                        metrics=metrics,
                        error=None,
                    )
                ]

            with patch(
                "evaluation.benchmark.compare_algorithms",
                side_effect=fake_compare,
            ) as compare:
                results_path, summary_path = run_benchmark(
                    dataset,
                    manifest,
                    output,
                    mask_types=("rectangle",),
                    methods=("Telea",),
                    max_dimension=64,
                )

            compare.assert_called_once()
            with results_path.open("r", encoding="utf-8-sig", newline="") as stream:
                result_rows = list(csv.DictReader(stream))
            with summary_path.open("r", encoding="utf-8-sig", newline="") as stream:
                summary_rows = list(csv.DictReader(stream))
            config = json.loads((output / "experiment.json").read_text(encoding="utf-8"))

            self.assertEqual(len(result_rows), 1)
            self.assertEqual(result_rows[0]["source"], "Test data")
            self.assertEqual(result_rows[0]["status"], "success")
            self.assertGreater(float(result_rows[0]["mask_coverage_percent"]), 0)
            self.assertTrue((output / result_rows[0]["result_image"]).is_file())
            self.assertEqual(summary_rows[0]["successful_cases"], "1")
            self.assertEqual(summary_rows[0]["infinite_psnr_cases"], "1")
            self.assertEqual(config["synthetic_damage"], "pixels under the mask are set to black (0) before inpainting")

    def test_refuses_to_overwrite_a_nonempty_output_directory(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            dataset = root / "original"
            dataset.mkdir()
            output = root / "run"
            output.mkdir()
            (output / "existing.txt").write_text("keep", encoding="utf-8")

            with self.assertRaises(FileExistsError):
                run_benchmark(dataset, root / "missing.csv", output)


if __name__ == "__main__":
    unittest.main()
