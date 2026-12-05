"""Tích hợp LaMa pretrained thông qua CLI chính thức của IOPaint."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Literal

import cv2
import numpy as np
from PIL import Image

from algorithms._validation import validate_inpainting_inputs

InferenceDevice = Literal["auto", "cpu", "cuda"]
_IOPAINT_TIMEOUT_SECONDS = 1800
_TORCH_DEVICE_CHECK = (
    "import torch; "
    "print('cuda' if torch.cuda.is_available() else 'cpu')"
)


def _get_model_dir() -> Path:
    """Chọn cache LaMa; Windows yêu cầu đường dẫn ASCII cho TorchScript."""
    override = os.environ.get("IMAGE_INPAINTING_LAMA_MODEL_DIR")
    if override:
        model_dir = Path(override).expanduser()
        model_dir = model_dir.resolve()
        if os.name == "nt" and not str(model_dir).isascii():
            raise RuntimeError(
                "IMAGE_INPAINTING_LAMA_MODEL_DIR phải dùng đường dẫn ASCII "
                "trên Windows do TorchScript không mở được checkpoint ở "
                "đường dẫn Unicode."
            )
        return model_dir

    local_app_data = os.environ.get("LOCALAPPDATA")
    cache_root = Path(local_app_data) if local_app_data else Path.home() / ".cache"
    model_dir = cache_root / "Image_Inpainting_Project" / "models" / "lama"
    if os.name == "nt" and not str(model_dir).isascii():
        model_dir = (
            Path(tempfile.gettempdir())
            / "Image_Inpainting_Project"
            / "models"
            / "lama"
        )
        if str(model_dir).isascii():
            return model_dir
        raise RuntimeError(
            "Không tìm thấy cache LaMa có đường dẫn ASCII. Đặt biến "
            "IMAGE_INPAINTING_LAMA_MODEL_DIR thành một thư mục ASCII, "
            "ví dụ C:\\Image_Inpainting_Project\\models\\lama."
        )
    return model_dir


def _find_iopaint_executable() -> Path:
    """Tìm CLI trong môi trường LaMa riêng hoặc PATH hiện tại."""
    override = os.environ.get("IOPAINT_EXECUTABLE")
    if override:
        candidate = Path(override).expanduser()
        if candidate.is_file():
            return candidate.resolve()
        located = shutil.which(override)
        if located:
            return Path(located).resolve()
        raise FileNotFoundError(
            f"IOPAINT_EXECUTABLE không trỏ tới file thực thi hợp lệ: {override}"
        )

    project_root = Path(__file__).resolve().parents[1]
    local_candidates = (
        project_root / ".venv-lama" / "Scripts" / "iopaint.exe",
        project_root / ".venv-lama" / "bin" / "iopaint",
    )
    for candidate in local_candidates:
        if candidate.is_file():
            return candidate

    located = shutil.which("iopaint")
    if located:
        return Path(located).resolve()
    raise FileNotFoundError(
        "Không tìm thấy IOPaint. Hãy tạo môi trường .venv-lama và cài "
        "requirements-lama.txt theo README."
    )


def _detect_torch_device(executable: Path) -> str:
    """Kiểm tra CUDA trong đúng Python environment chạy IOPaint."""
    python_name = "python.exe" if os.name == "nt" else "python"
    runtime_python = executable.with_name(python_name)
    if not runtime_python.is_file():
        runtime_python = Path(sys.executable)

    try:
        check = subprocess.run(
            [str(runtime_python), "-c", _TORCH_DEVICE_CHECK],
            check=False,
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError(f"Không thể kiểm tra thiết bị PyTorch: {exc}") from exc

    if check.returncode != 0:
        detail = (check.stderr or check.stdout).strip()
        raise RuntimeError(
            "Không kiểm tra được PyTorch trong môi trường IOPaint. "
            f"Chi tiết: {detail or 'không có thông tin lỗi'}"
        )
    detected = check.stdout.strip().splitlines()[-1].lower()
    if detected not in {"cpu", "cuda"}:
        raise RuntimeError(f"PyTorch trả về thiết bị không hợp lệ: {detected!r}")
    return detected


def get_lama_device(device: InferenceDevice = "auto") -> str:
    """Trả về thiết bị thực tế (``cpu`` hoặc ``cuda``) cho inference LaMa."""
    if device not in {"auto", "cpu", "cuda"}:
        raise ValueError("device phải là 'auto', 'cpu' hoặc 'cuda'.")
    executable = _find_iopaint_executable()
    if device == "cpu":
        return "cpu"

    detected = _detect_torch_device(executable)
    if device == "cuda" and detected != "cuda":
        raise RuntimeError(
            "Đã yêu cầu CUDA nhưng PyTorch trong môi trường IOPaint "
            "không phát hiện GPU tương thích."
        )
    return detected


def lama_inpainting(
    image: np.ndarray,
    mask: np.ndarray,
    *,
    device: InferenceDevice = "auto",
) -> np.ndarray:
    """Khôi phục vùng trắng bằng mô hình LaMa pretrained của IOPaint.

    Ảnh màu đầu vào/đầu ra theo thứ tự BGR như OpenCV; grayscale được chuyển
    thành RGB cho inference và chuyển lại grayscale ở kết quả. IOPaint tự tải
    model LaMa nếu chưa có trong cache. Pixel ngoài mask được chép nguyên từ
    ảnh đầu vào.
    """
    if device not in {"auto", "cpu", "cuda"}:
        raise ValueError("device phải là 'auto', 'cpu' hoặc 'cuda'.")
    source, normalized_mask, _ = validate_inpainting_inputs(image, mask, 1)
    if not np.any(normalized_mask):
        return source

    executable = _find_iopaint_executable()
    inference_device = (
        _detect_torch_device(executable) if device == "auto" else device
    )
    if inference_device not in {"cpu", "cuda"}:
        raise ValueError("device phải là 'auto', 'cpu' hoặc 'cuda'.")
    if device == "cuda" and _detect_torch_device(executable) != "cuda":
        raise RuntimeError(
            "Đã yêu cầu CUDA nhưng PyTorch trong môi trường IOPaint "
            "không phát hiện GPU tương thích."
        )

    model_dir = _get_model_dir()
    model_dir.mkdir(parents=True, exist_ok=True)

    try:
        with tempfile.TemporaryDirectory(prefix="image-inpainting-lama-") as temp_dir:
            temp_path = Path(temp_dir)
            input_path = temp_path / "input.png"
            mask_path = temp_path / "mask.png"
            output_dir = temp_path / "output"
            output_dir.mkdir()
            output_path = output_dir / "input.png"

            if source.ndim == 2:
                rgb_image = cv2.cvtColor(source, cv2.COLOR_GRAY2RGB)
            else:
                # Ghi input thành RGB vì IOPaint đọc ảnh bằng PIL RGB.
                rgb_image = cv2.cvtColor(source, cv2.COLOR_BGR2RGB)
            Image.fromarray(rgb_image).save(input_path, format="PNG")
            Image.fromarray(normalized_mask, mode="L").save(mask_path, format="PNG")

            command = [
                str(executable),
                "run",
                "--model=lama",
                f"--device={inference_device}",
                f"--image={input_path}",
                f"--mask={mask_path}",
                f"--output={output_dir}",
                f"--model-dir={model_dir}",
            ]
            try:
                completed = subprocess.run(
                    command,
                    check=False,
                    capture_output=True,
                    text=True,
                    timeout=_IOPAINT_TIMEOUT_SECONDS,
                )
            except subprocess.TimeoutExpired as exc:
                raise RuntimeError(
                    "Inference LaMa vượt quá thời gian chờ 30 phút."
                ) from exc
            except OSError as exc:
                raise RuntimeError(f"Không thể chạy IOPaint: {exc}") from exc

            if completed.returncode != 0:
                detail = (completed.stderr or completed.stdout).strip()
                raise RuntimeError(
                    "IOPaint chạy LaMa thất bại. Kiểm tra kết nối tải model, "
                    "checkpoint và cấu hình thiết bị. "
                    f"Chi tiết: {detail[-4000:] or 'không có thông tin lỗi'}"
                )
            if not output_path.is_file():
                detail = (completed.stderr or completed.stdout).strip()
                raise RuntimeError(
                    "IOPaint kết thúc nhưng không tạo ảnh kết quả "
                    f"{output_path.name}. {detail[-2000:]}"
                )

            from preprocessing.image_loader import load_image

            restored = load_image(output_path)
    except (OSError, ValueError) as exc:
        raise RuntimeError(f"Không thể đọc/ghi dữ liệu inference LaMa: {exc}") from exc

    if source.ndim == 2 and restored.ndim == 3:
        restored = cv2.cvtColor(restored, cv2.COLOR_BGR2GRAY)
    if restored.shape != source.shape:
        raise RuntimeError(
            "Kích thước kết quả LaMa không khớp ảnh đầu vào: "
            f"{restored.shape} != {source.shape}."
        )

    restored[normalized_mask == 0] = source[normalized_mask == 0]
    return restored
