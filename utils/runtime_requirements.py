"""Runtime checks for dependencies with version-sensitive Streamlit APIs."""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
import sys


def ensure_drawable_canvas_v1() -> None:
    """Fail early with the project launch command if the wrong canvas is installed."""
    project_directory = Path(__file__).resolve().parents[1]
    project_python = project_directory / ".venv" / "Scripts" / "python.exe"
    try:
        installed_version = version("streamlit-drawable-canvas")
    except PackageNotFoundError as error:
        installed_version = "not installed"
        cause = error
    else:
        cause = None

    if installed_version.startswith("0.9."):
        return

    message = (
        "Môi trường Python hiện tại không tương thích: "
        f"{sys.executable} đang có streamlit-drawable-canvas {installed_version}. "
        "Dự án yêu cầu phiên bản 0.9.x. Hãy chạy trong PowerShell:\n"
        f"Set-Location -LiteralPath '{project_directory}'\n"
        f"& '{project_python}' -m streamlit run app.py"
    )
    raise RuntimeError(message) from cause
