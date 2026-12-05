import unittest

import numpy as np

from algorithms.navier_stokes import navier_stokes_inpainting
from algorithms.telea import telea_inpainting
from evaluation.metrics import compute_quality_metrics


class InpaintingWorkflowTests(unittest.TestCase):
    def test_synthetic_damage_restoration_improves_mask_quality(self) -> None:
        reference = np.full((64, 64, 3), 120, dtype=np.uint8)
        mask = np.zeros((64, 64), dtype=np.uint8)
        mask[20:44, 20:44] = 255
        damaged = reference.copy()
        damaged[mask > 0] = 0
        baseline = compute_quality_metrics(reference, damaged, mask)

        algorithms = (
            ("Telea", telea_inpainting),
            ("Navier-Stokes", navier_stokes_inpainting),
        )
        for name, algorithm in algorithms:
            with self.subTest(algorithm=name):
                restored = algorithm(damaged, mask, radius=3)
                metrics = compute_quality_metrics(reference, restored, mask)

                self.assertEqual(restored.shape, reference.shape)
                self.assertEqual(restored.dtype, np.uint8)
                np.testing.assert_array_equal(restored[mask == 0], damaged[mask == 0])
                self.assertGreater(metrics.masked_psnr_db, baseline.masked_psnr_db)
                self.assertGreater(metrics.masked_ssim, baseline.masked_ssim)


if __name__ == "__main__":
    unittest.main()
