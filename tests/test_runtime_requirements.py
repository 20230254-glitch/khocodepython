import unittest
from unittest.mock import patch

from utils.runtime_requirements import ensure_drawable_canvas_v1


class RuntimeRequirementsTests(unittest.TestCase):
    def test_accepts_drawable_canvas_v09(self) -> None:
        with patch("utils.runtime_requirements.version", return_value="0.9.3"):
            ensure_drawable_canvas_v1()

    def test_explains_how_to_select_the_project_environment(self) -> None:
        with patch("utils.runtime_requirements.version", return_value="0.13.0"):
            with self.assertRaisesRegex(
                RuntimeError,
                r"streamlit-drawable-canvas 0\.13\.0",
            ) as raised:
                ensure_drawable_canvas_v1()

        self.assertIn("-m streamlit run app.py", str(raised.exception))
        self.assertIn("Image_Inpainting_Project", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
