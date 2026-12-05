from __future__ import annotations

from io import BytesIO
import importlib.util
from pathlib import Path
import unittest

import numpy as np
from PIL import Image


class StreamlitAppTests(unittest.TestCase):
    @staticmethod
    def _png_bytes(image: np.ndarray) -> bytes:
        buffer = BytesIO()
        Image.fromarray(image).save(buffer, format="PNG")
        return buffer.getvalue()

    @unittest.skipUnless(
        importlib.util.find_spec("streamlit") is not None,
        "Streamlit UI tests require the base application environment.",
    )
    def test_accepts_input_and_reference_images(self) -> None:
        from streamlit.testing.v1 import AppTest

        app_path = Path(__file__).resolve().parents[1] / "app.py"
        image_bytes = self._png_bytes(
            np.full((32, 32, 3), 120, dtype=np.uint8)
        )
        app = AppTest.from_file(str(app_path)).run(timeout=30)

        app.file_uploader[0].set_value(("input.png", image_bytes, "image/png"))
        app.run(timeout=30)
        self.assertEqual(len(app.exception), 0)
        self.assertEqual(len(app.file_uploader), 2)
        self.assertEqual(
            list(app.selectbox[1].options),
            ["Telea Inpainting", "Navier-Stokes Inpainting", "LaMa Deep Learning"],
        )

        app.file_uploader[1].set_value(
            ("reference.png", image_bytes, "image/png")
        )
        app.run(timeout=30)

        self.assertEqual(len(app.exception), 0)
        self.assertEqual(len(app.button), 3)


if __name__ == "__main__":
    unittest.main()
