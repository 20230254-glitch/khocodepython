import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

from algorithms.lama import get_lama_device, lama_inpainting


class LamaAdapterTests(unittest.TestCase):
    def test_auto_device_reads_torch_environment(self) -> None:
        with (
            patch("algorithms.lama._find_iopaint_executable") as find_executable,
            patch("algorithms.lama._detect_torch_device", return_value="cuda"),
        ):
            find_executable.return_value = Path("iopaint.exe")
            self.assertEqual(get_lama_device("auto"), "cuda")

    def test_cpu_device_does_not_require_iopaint_for_noop(self) -> None:
        image = np.full((8, 10, 3), 75, dtype=np.uint8)
        mask = np.zeros((8, 10), dtype=np.uint8)

        with patch("algorithms.lama._find_iopaint_executable") as find_executable:
            result = lama_inpainting(image, mask, device="cpu")

        find_executable.assert_not_called()
        np.testing.assert_array_equal(result, image)
        self.assertIsNot(result, image)

    def test_runs_cli_and_preserves_pixels_outside_mask(self) -> None:
        image = np.full((12, 16, 3), (15, 60, 120), dtype=np.uint8)
        mask = np.zeros((12, 16), dtype=np.uint8)
        mask[4:8, 5:11] = 255

        def fake_cli(
            command,
            *,
            check: bool,
            capture_output: bool,
            text: bool,
            timeout: int,
        ):
            self.assertFalse(check)
            self.assertTrue(capture_output)
            self.assertTrue(text)
            self.assertGreater(timeout, 0)
            output_dir = Path(command[6].split("=", 1)[1])
            result = np.full((12, 16, 3), (220, 180, 90), dtype=np.uint8)
            Image.fromarray(result).save(output_dir / "input.png")
            return type("Completed", (), {"returncode": 0, "stdout": "", "stderr": ""})()

        with (
            patch("algorithms.lama._find_iopaint_executable", return_value=Path("iopaint.exe")),
            patch("algorithms.lama._detect_torch_device", return_value="cpu"),
            patch("algorithms.lama.subprocess.run", side_effect=fake_cli) as run,
        ):
            restored = lama_inpainting(image, mask, device="auto")

        self.assertEqual(restored.shape, image.shape)
        np.testing.assert_array_equal(restored[mask == 0], image[mask == 0])
        self.assertTrue(np.all(restored[mask > 0] == (90, 180, 220)))
        self.assertIn("--model=lama", run.call_args.args[0])
        self.assertIn("--device=cpu", run.call_args.args[0])

    def test_reports_failed_model_download_or_inference(self) -> None:
        image = np.zeros((4, 5, 3), dtype=np.uint8)
        mask = np.zeros((4, 5), dtype=np.uint8)
        mask[1:3, 1:3] = 255
        failed = type(
            "Completed",
            (),
            {"returncode": 1, "stdout": "", "stderr": "model download failed"},
        )()

        with (
            patch("algorithms.lama._find_iopaint_executable", return_value=Path("iopaint.exe")),
            patch("algorithms.lama._detect_torch_device", return_value="cpu"),
            patch("algorithms.lama.subprocess.run", return_value=failed),
            self.assertRaisesRegex(RuntimeError, "model download failed"),
        ):
            lama_inpainting(image, mask)

    def test_rejects_unsupported_device(self) -> None:
        with self.assertRaises(ValueError):
            get_lama_device("tpu")

    def test_rejects_cuda_when_runtime_has_no_gpu(self) -> None:
        with (
            patch("algorithms.lama._find_iopaint_executable", return_value=Path("iopaint.exe")),
            patch("algorithms.lama._detect_torch_device", return_value="cpu"),
            self.assertRaisesRegex(RuntimeError, "không phát hiện GPU"),
        ):
            get_lama_device("cuda")


if __name__ == "__main__":
    unittest.main()
