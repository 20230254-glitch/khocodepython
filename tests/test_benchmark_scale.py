import csv
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

try:
    import torch
except ImportError as error:
    raise unittest.SkipTest("Scaled LaMa benchmark tests require optional PyTorch.") from error

from evaluation.benchmark_scale import _load_case, _paired_deltas, run_scaled_benchmark


class _ZeroModel(torch.nn.Module):
    def forward(self, image: torch.Tensor, mask: torch.Tensor) -> torch.Tensor:
        return torch.zeros_like(image)


class ScaledBenchmarkTests(unittest.TestCase):
    def test_load_case_is_repeatable_and_keeps_reference_dimensions(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            image = np.full((48, 64, 3), 120, dtype=np.uint8)
            Image.fromarray(image).save(root / "sample.png")
            entry = {"filename": "sample.png"}

            first = _load_case(0, entry, root, size=32, seed=10)
            second = _load_case(0, entry, root, size=32, seed=10)

        for first_item, second_item in zip(first, second):
            np.testing.assert_array_equal(first_item, second_item)
        self.assertEqual(first[0].shape, (32, 32, 3))
        self.assertEqual(first[1].shape, (32, 32, 3))
        self.assertEqual(set(np.unique(first[2]).tolist()), {0, 255})

    def test_runner_compares_classic_methods_and_three_lama_checkpoints(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            dataset = root / "images"
            dataset.mkdir()
            for index in range(2):
                y, x = np.indices((40, 48))
                pixels = np.stack(
                    (
                        (x * 5 + y * 2 + index * 30) % 256,
                        (x * 3 + y * 7 + index * 20) % 256,
                        (x * 9 + y + index * 10) % 256,
                    ),
                    axis=-1,
                ).astype(np.uint8)
                Image.fromarray(pixels).save(dataset / f"{index}.png")
            manifest = root / "manifest.csv"
            manifest.write_text(
                "filename,source,source_url,license,notes\n"
                "0.png,Test,https://example.test/0,CC0,one\n"
                "1.png,Test,https://example.test/1,CC0,two\n",
                encoding="utf-8",
            )
            example = (torch.zeros(1, 3, 32, 32), torch.zeros(1, 1, 32, 32))
            checkpoint = root / "model.pt"
            torch.jit.trace(_ZeroModel(), example).save(str(checkpoint))
            output = root / "results"

            run_scaled_benchmark(
                dataset,
                manifest,
                output,
                pretrained_checkpoint=checkpoint,
                checkpoint_2500=checkpoint,
                checkpoint_wall=checkpoint,
                image_size=32,
            )

            with (output / "results.csv").open(
                encoding="utf-8-sig", newline=""
            ) as stream:
                rows = list(csv.DictReader(stream))
            paired = json.loads((output / "paired_deltas.json").read_text(encoding="utf-8"))
            methods = {row["method"] for row in rows}

        self.assertEqual(len(rows), 10)
        self.assertEqual(
            methods,
            {
                "Telea",
                "Navier-Stokes",
                "LaMa pretrained",
                "LaMa + 2.500 train",
                "LaMa + 2.500 + 150 tường",
            },
        )
        self.assertTrue(all(row["status"] == "success" for row in rows))
        self.assertEqual(
            set(paired["comparisons"]),
            {
                "Telea",
                "Navier-Stokes",
                "LaMa pretrained",
                "LaMa + 2.500 + 150 tường",
            },
        )

    def test_paired_deltas_use_only_common_successful_cases(self) -> None:
        rows = [
            {"filename": "a", "method": "base", "status": "success", "masked_psnr_db": 10, "masked_ssim": 0.4},
            {"filename": "b", "method": "base", "status": "success", "masked_psnr_db": 20, "masked_ssim": 0.6},
            {"filename": "a", "method": "new", "status": "success", "masked_psnr_db": 11, "masked_ssim": 0.5},
            {"filename": "b", "method": "new", "status": "success", "masked_psnr_db": 22, "masked_ssim": 0.7},
            {"filename": "c", "method": "new", "status": "success", "masked_psnr_db": 30, "masked_ssim": 0.8},
        ]
        result = _paired_deltas(rows, "base", ["new"])["new"]["masked_psnr_db"]

        self.assertEqual(result["paired_cases"], 2)
        self.assertEqual(result["mean_delta"], 1.5)
        self.assertEqual(result["improved_cases"], 2)
        self.assertEqual(result["worse_cases"], 0)


if __name__ == "__main__":
    unittest.main()
