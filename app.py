"""Ứng dụng Streamlit khôi phục vùng ảnh bằng Image Inpainting."""

from __future__ import annotations

import hashlib
import time

from utils.runtime_requirements import ensure_drawable_canvas_v1

ensure_drawable_canvas_v1()

import numpy as np
import pandas as pd
import streamlit as st
from PIL import Image
from streamlit_drawable_canvas import CanvasResult, st_canvas

from algorithms.lama import InferenceDevice, get_lama_device, lama_inpainting
from algorithms.navier_stokes import navier_stokes_inpainting
from algorithms.telea import telea_inpainting
from evaluation.comparison import AlgorithmComparison, compare_algorithms
from evaluation.metrics import compute_quality_metrics
from evaluation.report import comparison_results_to_csv
from preprocessing.image_loader import load_image
from preprocessing.mask_processor import normalize_mask
from utils.canvas_compat import install_canvas_image_compatibility
from utils.image_utils import encode_png, image_to_rgb, mask_from_canvas, overlay_mask

install_canvas_image_compatibility()

st.set_page_config(
    page_title="Image Inpainting | Image Restoration",
    page_icon="🖼️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
    .block-container {padding-top: 2rem; padding-bottom: 3rem; max-width: 1440px;}
    .hero {
        padding: 1.6rem 1.8rem; border-radius: 18px; margin-bottom: 1.2rem;
        background: linear-gradient(120deg, #10243a 0%, #173c59 55%, #176b70 100%);
        color: #f5fbff;
    }
    .hero h1 {margin: 0 0 .45rem 0; font-size: 2rem; color: #fff;}
    .hero p {margin: 0; color: #d3e6ee;}
    .section-title {margin: 1.5rem 0 .6rem 0; font-weight: 700;}
    div[data-testid="stMetric"] {
        padding: .8rem 1rem; border: 1px solid rgba(120,140,160,.22);
        border-radius: 12px; background: rgba(120,140,160,.06);
    }
    </style>
    <div class="hero">
      <h1>IMAGE INPAINTING</h1>
      <p>IMAGE RESTORATION SYSTEM · Khôi phục vùng ảnh bị mất hoặc che khuất</p>
    </div>
    """,
    unsafe_allow_html=True,
)

st.caption(
    "Tải ảnh, tô vùng cần khôi phục và chọn thuật toán. "
    "Ảnh màu được xử lý theo đúng thứ tự kênh BGR/RGB; ảnh gốc không bị ghi đè."
)


def _as_inference_device(value: str) -> InferenceDevice:
    if value in {"auto", "cpu", "cuda"}:
        return value  # narrowed to the supported device literals
    raise ValueError(f"Thiết bị inference không hợp lệ: {value}")


def _format_metric(value: float | None, suffix: str = "") -> str:
    if value is None:
        return "N/A"
    if np.isinf(value):
        return f"∞{suffix}"
    return f"{value:.3f}{suffix}"


@st.cache_data(show_spinner=False)
def _detect_device(requested_device: InferenceDevice) -> str:
    return get_lama_device(requested_device)


st.markdown("### 1 · Tải ảnh")
uploaded_file = st.file_uploader(
    "Chọn ảnh đầu vào",
    type=["jpg", "jpeg", "png"],
    accept_multiple_files=False,
    help="Hỗ trợ JPG, JPEG và PNG.",
)

if uploaded_file is None:
    st.info("Tải một ảnh lên để bắt đầu tạo mask và khôi phục.")
    st.stop()

image_bytes = uploaded_file.getvalue()
image_id = hashlib.sha256(image_bytes).hexdigest()[:16]
try:
    image = load_image(image_bytes)
except (TypeError, ValueError) as error:
    st.error(f"Không thể đọc ảnh: {error}")
    st.stop()

if st.session_state.get("active_image_id") != image_id:
    st.session_state["active_image_id"] = image_id
    st.session_state["canvas_revision"] = 0
    st.session_state.pop("inpainting_result", None)
    st.session_state.pop("comparison_results", None)

reference_file = st.file_uploader(
    "Ảnh tham chiếu gốc (tùy chọn, cùng kích thước và căn chỉnh với ảnh đầu vào)",
    type=["jpg", "jpeg", "png"],
    accept_multiple_files=False,
    help="Cần ảnh gốc chưa bị khuyết để tính PSNR/SSIM.",
    key="reference-image-upload",
)
reference_image: np.ndarray | None = None
reference_id: str | None = None
if reference_file is not None:
    reference_bytes = reference_file.getvalue()
    reference_id = hashlib.sha256(reference_bytes).hexdigest()[:16]
    try:
        loaded_reference = load_image(reference_bytes)
    except (TypeError, ValueError) as error:
        st.error(f"Không thể đọc ảnh tham chiếu: {error}")
    else:
        if loaded_reference.shape != image.shape:
            st.warning(
                "Ảnh tham chiếu phải có cùng kích thước với ảnh đầu vào; "
                "PSNR/SSIM sẽ không được tính."
            )
        else:
            reference_image = loaded_reference

image_height, image_width = image.shape[:2]
try:
    with Image.open(uploaded_file) as decoded_image:
        image_format = decoded_image.format or uploaded_file.type or "Không xác định"
except (OSError, ValueError):
    image_format = uploaded_file.type or "Không xác định"

info_columns = st.columns(4)
info_columns[0].metric("Chiều rộng", f"{image_width:,} px")
info_columns[1].metric("Chiều cao", f"{image_height:,} px")
info_columns[2].metric("Định dạng", image_format.upper())
info_columns[3].metric("Kích thước", f"{len(image_bytes) / 1024:.1f} KB")

image_rgb = image_to_rgb(image)
image_columns = st.columns(2 if reference_image is not None else 1)
image_columns[0].image(
    image_rgb,
    caption="Ảnh đầu vào",
    width="stretch",
)
if reference_image is not None:
    image_columns[1].image(
        image_to_rgb(reference_image),
        caption="Ảnh tham chiếu gốc",
        width="stretch",
    )

st.markdown("### 2 · Tạo mask")
st.write(
    "Tô lên vùng ảnh cần khôi phục. Nét vẽ được chuyển thành mask trắng; vùng "
    "không tô giữ màu đen. Có thể dùng thanh công cụ canvas để undo/redo/reset."
)

canvas_max_width = 760
canvas_max_height = 560
canvas_scale = min(
    1.0,
    canvas_max_width / image_width,
    canvas_max_height / image_height,
)
canvas_width = max(1, round(image_width * canvas_scale))
canvas_height = max(1, round(image_height * canvas_scale))
canvas_background = Image.fromarray(image_rgb).resize(
    (canvas_width, canvas_height),
    resample=Image.Resampling.LANCZOS,
)
background_rgb = np.asarray(canvas_background, dtype=np.uint8)

mask_controls = st.columns([1, 1, 2])
with mask_controls[0]:
    brush_size = st.slider(
        "Kích thước bút (px)",
        min_value=3,
        max_value=60,
        value=20,
        step=1,
    )
with mask_controls[1]:
    drawing_tool = st.selectbox(
        "Công cụ vẽ",
        options=["Vẽ tự do", "Hình chữ nhật"],
        index=0,
    )
with mask_controls[2]:
    st.write("")
    st.write("")
    if st.button("Xóa toàn bộ mask", help="Làm trống canvas để tạo mask mới."):
        st.session_state["canvas_revision"] += 1
        st.session_state.pop("inpainting_result", None)
        st.rerun()

canvas_key = f"mask-{image_id}-{st.session_state['canvas_revision']}"
canvas_result = st_canvas(
    background_image=canvas_background,
    stroke_width=brush_size,
    stroke_color="rgba(255, 30, 30, 0.90)",
    fill_color="rgba(255, 30, 30, 0.35)",
    drawing_mode="freedraw" if drawing_tool == "Vẽ tự do" else "rect",
    update_streamlit=True,
    height=canvas_height,
    width=canvas_width,
    display_toolbar=True,
    key=canvas_key,
)

if isinstance(canvas_result, CanvasResult):
    try:
        canvas_image_data = canvas_result.image_data
        if canvas_image_data is None:
            canvas_mask = np.zeros(image.shape[:2], dtype=np.uint8)
        else:
            canvas_mask = mask_from_canvas(
                canvas_image_data,
                background_rgb,
                image.shape[:2],
            )
    except (TypeError, ValueError) as error:
        st.error(f"Không thể chuyển nét vẽ thành mask: {error}")
        st.stop()
else:
    canvas_mask = np.zeros(image.shape[:2], dtype=np.uint8)

canvas_mask = normalize_mask(canvas_mask, image.shape[:2])
mask_pixels = int(np.count_nonzero(canvas_mask))
mask_coverage = mask_pixels / (image_height * image_width) * 100

mask_preview_columns = st.columns([2, 1])
with mask_preview_columns[0]:
    st.image(canvas_mask, caption="Mask xem trước (trắng = khôi phục)", clamp=True)
with mask_preview_columns[1]:
    st.metric("Diện tích mask", f"{mask_coverage:.2f}%")
    if mask_pixels == 0:
        st.info("Vẽ một vùng trên ảnh để bật xử lý.")

st.markdown("### 3 · Chọn thuật toán")
algorithm = st.selectbox(
    "Phương pháp khôi phục",
    options=["Telea Inpainting", "Navier-Stokes Inpainting", "LaMa Deep Learning"],
)

radius = st.slider(
    "Bán kính inpainting (px)",
    min_value=1,
    max_value=15,
    value=3,
    help="Dùng cho Telea và Navier-Stokes; LaMa bỏ qua tham số này.",
)
lama_device: str | None = None
lama_ready = True
comparison_device: InferenceDevice = "auto"
if algorithm == "LaMa Deep Learning":
    selected_device = st.selectbox(
        "Thiết bị inference",
        options=["auto", "cpu", "cuda"],
        format_func={
            "auto": "Tự động phát hiện",
            "cpu": "CPU",
            "cuda": "GPU CUDA",
        }.get,
    )
    comparison_device = _as_inference_device(selected_device)
    try:
        lama_device = _detect_device(comparison_device)
        st.info(f"LaMa sẵn sàng · thiết bị inference: **{lama_device.upper()}**")
    except (FileNotFoundError, RuntimeError, ValueError) as error:
        lama_ready = False
        st.error(f"LaMa chưa sẵn sàng: {error}")

st.markdown("### 4 · Khôi phục")
process_columns = st.columns(2)
process_clicked = process_columns[0].button(
    "Bắt đầu khôi phục",
    type="primary",
    disabled=mask_pixels == 0 or (algorithm == "LaMa Deep Learning" and not lama_ready),
)
compare_clicked = process_columns[1].button(
    "So sánh cả 3 thuật toán",
    disabled=mask_pixels == 0,
    help="Chạy cùng ảnh và mask qua Telea, Navier-Stokes và LaMa.",
)

current_mask_hash = hashlib.sha256(canvas_mask.tobytes()).hexdigest()
comparison_signature = hashlib.sha256(
    f"{image_id}:{reference_id or ''}:{radius}:{comparison_device}".encode("utf-8")
    + canvas_mask.tobytes()
).hexdigest()

if process_clicked:
    start_time = time.perf_counter()
    try:
        with st.spinner(f"Đang xử lý bằng {algorithm}..."):
            if algorithm == "Telea Inpainting":
                restored = telea_inpainting(image, canvas_mask, radius)
            elif algorithm == "Navier-Stokes Inpainting":
                restored = navier_stokes_inpainting(image, canvas_mask, radius)
            else:
                restored = lama_inpainting(
                    image,
                    canvas_mask,
                    device=lama_device or "auto",
                )
        processing_seconds = time.perf_counter() - start_time
        if restored.shape != image.shape or restored.dtype != np.uint8:
            raise RuntimeError(
                f"Thuật toán trả về shape={restored.shape}, dtype={restored.dtype}; "
                f"cần shape={image.shape}, dtype=uint8."
            )
        metrics = None
        metrics_error = None
        if reference_image is not None:
            try:
                metrics = compute_quality_metrics(
                    reference_image,
                    restored,
                    canvas_mask,
                )
            except ValueError as error:
                metrics_error = str(error)
        st.session_state["inpainting_result"] = {
            "image_id": image_id,
            "mask_hash": current_mask_hash,
            "reference_id": reference_id,
            "algorithm": algorithm,
            "radius": radius,
            "device": lama_device,
            "image": restored,
            "seconds": processing_seconds,
            "metrics": metrics,
            "metrics_error": metrics_error,
        }
        if metrics_error is not None:
            st.warning(f"Không thể tính PSNR/SSIM: {metrics_error}")
    except (FileNotFoundError, OSError, RuntimeError, TypeError, ValueError) as error:
        st.session_state.pop("inpainting_result", None)
        st.error(f"Khôi phục thất bại: {error}")

if compare_clicked:
    try:
        with st.spinner("Đang so sánh cả 3 thuật toán..."):
            comparison = compare_algorithms(
                image,
                canvas_mask,
                reference=reference_image,
                radius=radius,
                device=comparison_device,
            )
        st.session_state["comparison_results"] = {
            "signature": comparison_signature,
            "results": comparison,
        }
    except (TypeError, ValueError) as error:
        st.session_state.pop("comparison_results", None)
        st.error(f"Không thể so sánh các thuật toán: {error}")

result = st.session_state.get("inpainting_result")
if (
    result is not None
    and result["image_id"] == image_id
    and result["mask_hash"] == current_mask_hash
    and result["reference_id"] == reference_id
    and result["algorithm"] == algorithm
    and result["radius"] == radius
    and result["device"] == lama_device
):
    st.markdown("### 5 · Kết quả")
    restored_rgb = image_to_rgb(result["image"])
    comparison_overlay = overlay_mask(image_rgb, canvas_mask)
    result_columns = st.columns(3)
    result_columns[0].image(image_rgb, caption="Ảnh đầu vào", width="stretch")
    result_columns[1].image(
        comparison_overlay,
        caption="Vùng mask",
        width="stretch",
    )
    result_columns[2].image(
        restored_rgb,
        caption=f"Kết quả · {algorithm}",
        width="stretch",
    )

    result_info = st.columns(3)
    result_info[0].metric("Thời gian xử lý", f"{result['seconds']:.3f} giây")
    result_info[1].metric("Thuật toán", algorithm)
    result_info[2].metric(
        "Thiết bị",
        result["device"].upper() if result["device"] else "CPU",
    )
    if result["metrics"] is not None:
        st.markdown("#### PSNR/SSIM so với ảnh tham chiếu")
        metrics_columns = st.columns(4)
        metrics_columns[0].metric(
            "PSNR toàn ảnh",
            _format_metric(result["metrics"].psnr_db, " dB"),
        )
        metrics_columns[1].metric(
            "SSIM toàn ảnh",
            _format_metric(result["metrics"].ssim),
        )
        metrics_columns[2].metric(
            "PSNR trong mask",
            _format_metric(result["metrics"].masked_psnr_db, " dB"),
        )
        metrics_columns[3].metric(
            "SSIM trong mask",
            _format_metric(result["metrics"].masked_ssim),
        )
    elif reference_image is None:
        st.info("Tải ảnh tham chiếu gốc để tính PSNR và SSIM.")
    elif result["metrics_error"] is not None:
        st.warning(f"Không thể tính PSNR/SSIM: {result['metrics_error']}")
    st.download_button(
        "Tải ảnh khôi phục (PNG)",
        data=encode_png(result["image"]),
        file_name=f"{uploaded_file.name.rsplit('.', 1)[0]}_restored.png",
        mime="image/png",
        type="primary",
    )

comparison_record = st.session_state.get("comparison_results")
if (
    comparison_record is not None
    and comparison_record["signature"] == comparison_signature
):
    comparison_results: list[AlgorithmComparison] = comparison_record["results"]
    st.markdown("### 6 · Bảng so sánh thuật toán")
    comparison_rows = []
    for comparison_result in comparison_results:
        metrics = comparison_result.metrics
        comparison_rows.append(
            {
                "Thuật toán": comparison_result.method,
                "Trạng thái": (
                    "Thành công"
                    if comparison_result.error is None
                    else f"Lỗi: {comparison_result.error}"
                ),
                "Thời gian (giây)": comparison_result.seconds,
                "PSNR toàn ảnh (dB)": metrics.psnr_db if metrics else np.nan,
                "SSIM toàn ảnh": metrics.ssim if metrics else np.nan,
                "PSNR trong mask (dB)": (
                    metrics.masked_psnr_db if metrics else np.nan
                ),
                "SSIM trong mask": (
                    metrics.masked_ssim if metrics else np.nan
                ),
            }
        )
        if comparison_result.error is not None:
            st.error(f"{comparison_result.method}: {comparison_result.error}")

    comparison_frame = pd.DataFrame(comparison_rows)
    st.dataframe(comparison_frame, width="stretch", hide_index=True)
    successful_results = [
        item
        for item in comparison_results
        if item.image is not None and item.error is None
    ]
    if reference_image is None:
        st.info(
            "PSNR/SSIM chưa có vì chưa tải ảnh tham chiếu gốc; "
            "bảng vẫn so sánh thời gian và ảnh đầu ra."
        )
    else:
        chart_rows = [
            {
                "Thuật toán": item.method,
                "SSIM toàn ảnh": item.metrics.ssim,
                "SSIM trong mask": item.metrics.masked_ssim,
            }
            for item in successful_results
            if item.metrics is not None
        ]
        if chart_rows:
            st.markdown("#### Biểu đồ SSIM")
            st.bar_chart(pd.DataFrame(chart_rows).set_index("Thuật toán"))

    if successful_results:
        st.markdown("#### Kết quả từng thuật toán")
        result_columns = st.columns(min(3, len(successful_results)))
        for column, comparison_result in zip(result_columns, successful_results):
            column.image(
                image_to_rgb(comparison_result.image),
                caption=(
                    f"{comparison_result.method} · "
                    f"{comparison_result.seconds:.3f} giây"
                ),
                width="stretch",
            )
    st.download_button(
        "Tải báo cáo so sánh (CSV)",
        data=comparison_results_to_csv(comparison_results),
        file_name="inpainting_comparison.csv",
        mime="text/csv",
    )
