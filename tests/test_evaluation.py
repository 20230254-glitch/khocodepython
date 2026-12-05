import csv
import io
import unittest
from unittest.mock import patch

import numpy as np

from evaluation.comparison import AlgorithmComparison, compare_algorithms
from evaluation.metrics import compute_quality_metrics
from evaluation.report import comparison_results_to_csv


class ImageQualityMetricTests(unittest.TestCase):
    def test_identical_color_and_grayscale_images_have_perfect_scores(self) -> None:
        for image in (
            np.full((16, 20, 3), 120, dtype=np.uint8),
            np.full((16, 20), 120, dtype=np.uint8),
        ):
            with self.subTest(shape=image.shape):
                mask = np.zeros(image.shape[:2], dtype=np.uint8)
                mask[4:12, 6:15] = 255

                metrics = compute_quality_metrics(image, image.copy(), mask)

                self.assertTrue(np.isinf(metrics.psnr_db))
                self.assertEqual(metrics.ssim, 1.0)
                self.assertTrue(np.isinf(metrics.masked_psnr_db))
                self.assertEqual(metrics.masked_ssim, 1.0)

    def test_masked_psnr_ignores_differences_outside_mask(self) -> None:
        reference = np.zeros((16, 16, 3), dtype=np.uint8)
        candidate = reference.copy()
        mask = np.zeros((16, 16), dtype=np.uint8)
        mask[5:11, 5:11] = 255
        candidate[mask == 0] = 20

        metrics = compute_quality_metrics(reference, candidate, mask)

        self.assertTrue(np.isinf(metrics.masked_psnr_db))
        self.assertLess(metrics.psnr_db, 30)

    def test_rejects_mismatched_images_invalid_mask_and_small_images(self) -> None:
        image = np.zeros((8, 8, 3), dtype=np.uint8)
        with self.assertRaises(ValueError):
            compute_quality_metrics(image, image[:7])
        with self.assertRaises(TypeError):
            compute_quality_metrics(image, image.astype(np.float32))
        with self.assertRaises(ValueError):
            compute_quality_metrics(image, image, np.zeros((4, 4), dtype=np.uint8))
        with self.assertRaises(ValueError):
            compute_quality_metrics(
                np.zeros((2, 8), dtype=np.uint8),
                np.zeros((2, 8), dtype=np.uint8),
            )


class AlgorithmComparisonTests(unittest.TestCase):
    def test_compares_all_algorithms_against_reference(self) -> None:
        image = np.full((16, 16, 3), 80, dtype=np.uint8)
        mask = np.zeros((16, 16), dtype=np.uint8)
        mask[4:12, 4:12] = 255

        with (
            patch("evaluation.comparison.telea_inpainting", return_value=image.copy()),
            patch(
                "evaluation.comparison.navier_stokes_inpainting",
                return_value=image.copy(),
            ),
            patch("evaluation.comparison.lama_inpainting", return_value=image.copy()),
        ):
            results = compare_algorithms(image, mask, image.copy())

        self.assertEqual([result.method for result in results], ["Telea", "Navier-Stokes", "LaMa"])
        self.assertTrue(all(result.error is None for result in results))
        self.assertTrue(all(result.image is not None for result in results))
        self.assertTrue(all(result.metrics is not None for result in results))
        self.assertTrue(all(result.seconds >= 0 for result in results))

    def test_reports_algorithm_failures_without_hiding_successes(self) -> None:
        image = np.full((16, 16, 3), 80, dtype=np.uint8)
        mask = np.zeros((16, 16), dtype=np.uint8)
        mask[4:12, 4:12] = 255

        with (
            patch(
                "evaluation.comparison.telea_inpainting",
                side_effect=RuntimeError("Telea unavailable"),
            ),
            patch(
                "evaluation.comparison.navier_stokes_inpainting",
                return_value=image.copy(),
            ),
            patch(
                "evaluation.comparison.lama_inpainting",
                side_effect=FileNotFoundError("LaMa environment missing"),
            ),
        ):
            results = compare_algorithms(image, mask)

        self.assertEqual(results[0].error, "Telea unavailable")
        self.assertIsNone(results[0].image)
        self.assertIsNone(results[1].error)
        self.assertEqual(results[2].error, "LaMa environment missing")

    def test_rejects_an_empty_mask(self) -> None:
        image = np.zeros((16, 16), dtype=np.uint8)
        with self.assertRaises(ValueError):
            compare_algorithms(image, np.zeros((16, 16), dtype=np.uint8))

    def test_runs_only_selected_methods(self) -> None:
        image = np.full((16, 16), 80, dtype=np.uint8)
        mask = np.zeros((16, 16), dtype=np.uint8)
        mask[4:12, 4:12] = 255

        results = compare_algorithms(image, mask, methods=("Telea",))

        self.assertEqual([result.method for result in results], ["Telea"])
        self.assertIsNone(results[0].error)

    def test_rejects_invalid_method_selection(self) -> None:
        image = np.zeros((16, 16), dtype=np.uint8)
        mask = np.zeros((16, 16), dtype=np.uint8)
        mask[4:12, 4:12] = 255

        with self.assertRaisesRegex(ValueError, "ít nhất một"):
            compare_algorithms(image, mask, methods=())
        with self.assertRaisesRegex(ValueError, "không được hỗ trợ"):
            compare_algorithms(image, mask, methods=("Unknown",))  # type: ignore[arg-type]

    def test_exports_comparison_rows_as_csv(self) -> None:
        metrics = compute_quality_metrics(
            np.zeros((8, 8), dtype=np.uint8),
            np.zeros((8, 8), dtype=np.uint8),
        )
        result = AlgorithmComparison(
            method="Telea",
            seconds=0.25,
            image=np.zeros((8, 8), dtype=np.uint8),
            metrics=metrics,
            error=None,
        )

        rows = list(
            csv.DictReader(
                io.StringIO(comparison_results_to_csv([result]).decode("utf-8-sig"))
            )
        )

        self.assertEqual(rows[0]["method"], "Telea")
        self.assertEqual(rows[0]["status"], "success")
        self.assertEqual(rows[0]["seconds"], "0.25")
        self.assertEqual(rows[0]["psnr_db"], "inf")


if __name__ == "__main__":
    unittest.main()
