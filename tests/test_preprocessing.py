import io
import unittest

import numpy as np
from PIL import Image

from preprocessing.image_loader import load_image
from preprocessing.mask_processor import load_mask, normalize_mask, resize_mask


class ImageLoaderTests(unittest.TestCase):
    def test_loads_color_as_bgr_without_mutating_source(self) -> None:
        rgb = np.zeros((4, 6, 3), dtype=np.uint8)
        rgb[:] = (10, 20, 30)
        encoded = io.BytesIO()
        Image.fromarray(rgb).save(encoded, format="PNG")

        image = load_image(encoded.getvalue())

        self.assertEqual(image.shape, (4, 6, 3))
        np.testing.assert_array_equal(image[0, 0], (30, 20, 10))
        np.testing.assert_array_equal(rgb[0, 0], (10, 20, 30))

    def test_loads_grayscale(self) -> None:
        source = Image.fromarray(np.full((3, 5), 127, dtype=np.uint8), mode="L")

        image = load_image(source)

        self.assertEqual(image.shape, (3, 5))
        self.assertEqual(int(image[0, 0]), 127)

    def test_resizes_large_image_without_changing_aspect_ratio(self) -> None:
        source = Image.fromarray(np.zeros((1200, 2400, 3), dtype=np.uint8))

        image = load_image(source, max_dimension=600)

        self.assertEqual(image.shape, (300, 600, 3))

    def test_rejects_invalid_image_and_max_dimension(self) -> None:
        with self.assertRaises(ValueError):
            load_image(b"not an image")
        with self.assertRaises(ValueError):
            load_image(Image.new("RGB", (4, 4)), max_dimension=0)


class MaskProcessorTests(unittest.TestCase):
    def test_normalizes_color_mask_and_enforces_expected_shape(self) -> None:
        source = np.zeros((6, 8, 3), dtype=np.uint8)
        source[1:3, 2:5] = 100

        mask = normalize_mask(source, (6, 8))

        self.assertEqual(mask.shape, (6, 8))
        self.assertEqual(set(np.unique(mask)), {0, 255})
        self.assertEqual(int(np.count_nonzero(mask)), 6)
        with self.assertRaises(ValueError):
            normalize_mask(source, (8, 6))

    def test_loads_and_resizes_mask_as_binary(self) -> None:
        grayscale = np.zeros((4, 6), dtype=np.uint8)
        grayscale[1:3, 2:4] = 255
        encoded = io.BytesIO()
        Image.fromarray(grayscale).save(encoded, format="PNG")

        loaded = load_mask(encoded.getvalue(), expected_shape=(4, 6))
        resized = resize_mask(loaded, (8, 12))

        self.assertEqual(set(np.unique(loaded)), {0, 255})
        self.assertEqual(resized.shape, (8, 12))
        self.assertEqual(set(np.unique(resized)), {0, 255})
        self.assertEqual(int(np.count_nonzero(resized)), 16)

    def test_rejects_invalid_mask_and_target_shape(self) -> None:
        with self.assertRaises(ValueError):
            load_mask(b"not a mask")
        with self.assertRaises(ValueError):
            resize_mask(np.zeros((2, 2), dtype=np.uint8), (0, 3))
        with self.assertRaises(TypeError):
            normalize_mask(np.ones((2, 2), dtype=np.complex64))


if __name__ == "__main__":
    unittest.main()
