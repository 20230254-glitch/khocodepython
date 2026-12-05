import unittest

import cv2
import numpy as np

from algorithms.navier_stokes import navier_stokes_inpainting
from algorithms.telea import telea_inpainting


ALGORITHMS = (
    ("Telea", telea_inpainting),
    ("Navier-Stokes", navier_stokes_inpainting),
)


def make_test_image(height: int, width: int) -> np.ndarray:
    x = np.arange(width, dtype=np.uint16)[None, :]
    y = np.arange(height, dtype=np.uint16)[:, None]
    image = np.empty((height, width, 3), dtype=np.uint8)
    image[:, :, 0] = (x % 256).astype(np.uint8)
    image[:, :, 1] = (y % 256).astype(np.uint8)
    image[:, :, 2] = ((x + y) % 256).astype(np.uint8)
    return image


class InpaintingTests(unittest.TestCase):
    def test_no_mask_returns_unmodified_copy(self) -> None:
        image = make_test_image(64, 80)
        mask = np.zeros(image.shape[:2], dtype=np.uint8)

        for name, algorithm in ALGORITHMS:
            with self.subTest(algorithm=name):
                result = algorithm(image, mask)
                np.testing.assert_array_equal(result, image)
                self.assertIsNot(result, image)

    def test_small_medium_large_rectangular_and_freeform_masks(self) -> None:
        image = make_test_image(160, 192)
        masks: dict[str, np.ndarray] = {}

        small = np.zeros(image.shape[:2], dtype=np.uint8)
        small[30:35, 40:45] = 255
        masks["small"] = small

        medium = np.zeros(image.shape[:2], dtype=np.uint8)
        cv2.circle(medium, (90, 75), 20, 255, thickness=-1)
        masks["medium"] = medium

        large = np.zeros(image.shape[:2], dtype=np.uint8)
        cv2.ellipse(large, (96, 80), (55, 35), 20, 0, 360, 255, thickness=-1)
        masks["large"] = large

        rectangle = np.zeros(image.shape[:2], dtype=np.uint8)
        rectangle[60:100, 70:120] = 255
        masks["rectangle"] = rectangle

        freeform = np.zeros(image.shape[:2], dtype=np.uint8)
        polygon = np.array([[30, 40], [80, 35], [95, 70], [65, 110], [25, 85]])
        cv2.fillPoly(freeform, [polygon], 255)
        masks["freeform"] = freeform

        for algorithm_name, algorithm in ALGORITHMS:
            for mask_name, mask in masks.items():
                with self.subTest(algorithm=algorithm_name, mask=mask_name):
                    source_before = image.copy()
                    result = algorithm(image, mask, radius=3)

                    self.assertEqual(result.shape, image.shape)
                    self.assertEqual(result.dtype, np.uint8)
                    self.assertFalse(np.shares_memory(result, image))
                    np.testing.assert_array_equal(image, source_before)
                    np.testing.assert_array_equal(result[mask == 0], image[mask == 0])
                    self.assertTrue(np.isfinite(result).all())

    def test_handles_large_image(self) -> None:
        image = make_test_image(1024, 1536)
        mask = np.zeros(image.shape[:2], dtype=np.uint8)
        cv2.rectangle(mask, (600, 400), (900, 650), 255, thickness=-1)

        for name, algorithm in ALGORITHMS:
            with self.subTest(algorithm=name):
                result = algorithm(image, mask, radius=3)
                self.assertEqual(result.shape, image.shape)
                np.testing.assert_array_equal(result[mask == 0], image[mask == 0])

    def test_supports_grayscale_input(self) -> None:
        image = np.arange(64 * 64, dtype=np.uint8).reshape(64, 64)
        mask = np.zeros((64, 64), dtype=np.uint8)
        mask[20:40, 20:40] = 255

        for name, algorithm in ALGORITHMS:
            with self.subTest(algorithm=name):
                result = algorithm(image, mask)
                self.assertEqual(result.shape, image.shape)
                np.testing.assert_array_equal(result[mask == 0], image[mask == 0])

    def test_rejects_invalid_inputs(self) -> None:
        image = make_test_image(16, 20)
        valid_mask = np.zeros(image.shape[:2], dtype=np.uint8)

        invalid_cases = (
            (image.astype(np.float32), valid_mask, 3),
            (image, np.zeros((10, 10), dtype=np.uint8), 3),
            (image, valid_mask, 0),
            (image, valid_mask, float("inf")),
            (np.zeros((16, 20, 4), dtype=np.uint8), valid_mask, 3),
        )
        for name, algorithm in ALGORITHMS:
            for invalid_image, mask, radius in invalid_cases:
                with self.subTest(algorithm=name, radius=radius):
                    with self.assertRaises((TypeError, ValueError)):
                        algorithm(invalid_image, mask, radius)


if __name__ == "__main__":
    unittest.main()
