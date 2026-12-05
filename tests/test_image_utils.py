import unittest

import numpy as np

from utils.image_utils import encode_png, image_to_rgb, mask_from_canvas, overlay_mask


class ImageUtilsTests(unittest.TestCase):
    def test_canvas_coordinates_are_resized_back_to_original_shape(self) -> None:
        background = np.full((8, 12, 3), (40, 80, 120), dtype=np.uint8)
        canvas = background.copy()
        canvas[2:5, 3:7] = (255, 0, 0)

        mask = mask_from_canvas(canvas, background, (16, 24))

        self.assertEqual(mask.shape, (16, 24))
        self.assertEqual(set(np.unique(mask)), {0, 255})
        self.assertEqual(int(np.count_nonzero(mask)), 3 * 4 * 4)

    def test_unmodified_canvas_produces_empty_mask(self) -> None:
        background = np.full((10, 14, 3), (20, 90, 150), dtype=np.uint8)
        canvas_rgba = np.zeros((10, 14, 4), dtype=np.uint8)

        mask = mask_from_canvas(canvas_rgba, background, (10, 14))

        self.assertEqual(int(np.count_nonzero(mask)), 0)

    def test_rgba_canvas_uses_alpha_as_drawn_mask(self) -> None:
        background = np.full((10, 14, 3), (20, 90, 150), dtype=np.uint8)
        canvas_rgba = np.zeros((10, 14, 4), dtype=np.uint8)
        canvas_rgba[2:5, 3:7, :3] = (255, 0, 0)
        canvas_rgba[2:5, 3:7, 3] = 128

        mask = mask_from_canvas(canvas_rgba, background, (10, 14))

        self.assertEqual(int(np.count_nonzero(mask)), 3 * 4)
        self.assertEqual(set(np.unique(mask)), {0, 255})

    def test_overlay_does_not_change_source_image(self) -> None:
        image = np.full((5, 8, 3), (30, 60, 90), dtype=np.uint8)
        mask = np.zeros((5, 8), dtype=np.uint8)
        mask[1:3, 2:5] = 255
        source_before = image.copy()

        overlay = overlay_mask(image, mask)

        self.assertEqual(overlay.shape, image.shape)
        self.assertFalse(np.array_equal(overlay[mask > 0], image[mask > 0]))
        np.testing.assert_array_equal(image, source_before)

    def test_bgr_conversion_and_png_encoding(self) -> None:
        image = np.zeros((3, 4, 3), dtype=np.uint8)
        image[:] = (30, 20, 10)

        rgb = image_to_rgb(image)
        encoded = encode_png(image)

        np.testing.assert_array_equal(rgb[0, 0], (10, 20, 30))
        self.assertTrue(encoded.startswith(b"\x89PNG\r\n\x1a\n"))


if __name__ == "__main__":
    unittest.main()
