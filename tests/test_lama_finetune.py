import random
import unittest

import numpy as np

try:
    import torch
except ImportError as error:
    raise unittest.SkipTest("LaMa fine-tuning tests require optional PyTorch.") from error

from training.finetune_lama import (
    _is_better_checkpoint,
    _masked_l1,
    make_mask,
    split_entries,
)


class LamaFineTuningTests(unittest.TestCase):
    def test_mask_is_repeatable_and_binary(self) -> None:
        first = make_mask(64, random.Random(12))
        second = make_mask(64, random.Random(12))
        np.testing.assert_array_equal(first, second)
        self.assertEqual(set(np.unique(first).tolist()), {0, 255})

    def test_split_is_disjoint_and_repeatable(self) -> None:
        entries = [{"filename": f"{index}.jpg"} for index in range(40)]
        train_a, validation_a = split_entries(
            entries, limit=20, validation_fraction=0.25, seed=3
        )
        train_b, validation_b = split_entries(
            entries, limit=20, validation_fraction=0.25, seed=3
        )
        self.assertEqual(train_a, train_b)
        self.assertEqual(validation_a, validation_b)
        self.assertFalse(
            {entry["filename"] for entry in train_a}
            & {entry["filename"] for entry in validation_a}
        )
        self.assertEqual(len(train_a) + len(validation_a), 20)

    def test_masked_loss_ignores_pixels_outside_mask(self) -> None:
        target = torch.zeros(1, 3, 8, 8)
        prediction = torch.ones_like(target)
        mask = torch.zeros(1, 1, 8, 8)
        mask[:, :, 2:6, 2:6] = 1
        first_loss = _masked_l1(prediction, target, mask)
        prediction[:, :, :2] = 100
        self.assertEqual(float(_masked_l1(prediction, target, mask)), float(first_loss))

    def test_best_checkpoint_uses_masked_psnr_and_keeps_first_tie(self) -> None:
        best = {"masked_psnr_db": 20.0, "masked_ssim": 0.9}
        self.assertTrue(_is_better_checkpoint({"masked_psnr_db": 21.0}, best))
        self.assertFalse(_is_better_checkpoint({"masked_psnr_db": 20.0}, best))
        self.assertFalse(_is_better_checkpoint({"masked_psnr_db": 19.0}, best))
        self.assertTrue(_is_better_checkpoint({"masked_psnr_db": 1.0}, None))


if __name__ == "__main__":
    unittest.main()
