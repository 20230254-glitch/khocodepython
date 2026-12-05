"""Build a Vietnamese results presentation from the held-out 2,500-image run."""

from __future__ import annotations

import csv
import json
import tempfile
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results" / "open_images_validation_2500_comparison"
DATASET = ROOT / "dataset" / "open_images_validation_2500"
FINETUNE_2500 = ROOT / "results" / "lama_finetune_2500" / "summary.json"
FINETUNE_WALL = ROOT / "results" / "lama_finetune_wall150_best" / "summary.json"
FINETUNE_COMPARISON = (
    ROOT / "results" / "lama_finetune_wall150_best" / "comparison.json"
)
OUTPUT = ROOT / "Thuyet_trinh_Inpainting_benchmark_2500_cap_nhat.pptx"

NAVY = RGBColor(20, 42, 66)
TEAL = RGBColor(13, 116, 113)
BLUE = RGBColor(48, 108, 170)
ORANGE = RGBColor(226, 138, 52)
GREEN = RGBColor(27, 145, 111)
INK = RGBColor(36, 52, 69)
MUTED = RGBColor(91, 108, 124)
PALE = RGBColor(243, 247, 250)
LINE = RGBColor(219, 227, 233)
WHITE = RGBColor(255, 255, 255)
FONT = "Aptos"
METHODS = (
    "Telea",
    "Navier-Stokes",
    "LaMa pretrained",
    "LaMa + 2.500 train",
    "LaMa + 2.500 + 150 tường",
)
METHOD_LABELS = {
    "Telea": "Telea",
    "Navier-Stokes": "Navier–Stokes",
    "LaMa pretrained": "LaMa pretrained",
    "LaMa + 2.500 train": "LaMa + 2.500 ảnh",
    "LaMa + 2.500 + 150 tường": "LaMa + 2.500 + 150 ảnh tường",
}
COLORS = ("#306CAA", "#E28A34", "#1B916F", "#39A88A", "#83BFA8")


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def _number(value: float, digits: int = 3) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def _text(
    slide,
    x: float,
    y: float,
    width: float,
    height: float,
    value: str,
    *,
    size: float = 14,
    color: RGBColor = INK,
    bold: bool = False,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    valign: MSO_ANCHOR = MSO_ANCHOR.MIDDLE,
) -> None:
    shape = slide.shapes.add_textbox(
        Inches(x), Inches(y), Inches(width), Inches(height)
    )
    frame = shape.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.margin_left = Inches(0.06)
    frame.margin_right = Inches(0.06)
    frame.margin_top = Inches(0.04)
    frame.margin_bottom = Inches(0.04)
    frame.vertical_anchor = valign
    for index, line in enumerate(value.split("\n")):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.text = line
        paragraph.alignment = align
        paragraph.font.name = FONT
        paragraph.font.size = Pt(size)
        paragraph.font.bold = bold
        paragraph.font.color.rgb = color
        paragraph.space_after = Pt(4)


def _box(
    slide,
    x: float,
    y: float,
    width: float,
    height: float,
    *,
    fill: RGBColor = WHITE,
    line: RGBColor = LINE,
) -> None:
    shape = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE,
        Inches(x),
        Inches(y),
        Inches(width),
        Inches(height),
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    shape.line.color.rgb = line
    shape.line.width = Pt(0.8)


def _card(
    slide,
    x: float,
    y: float,
    width: float,
    height: float,
    title: str,
    body: str,
    *,
    accent: RGBColor = TEAL,
    body_size: float = 12.5,
) -> None:
    _box(slide, x, y, width, height)
    stripe = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE,
        Inches(x + 0.02),
        Inches(y + 0.14),
        Inches(0.06),
        Inches(height - 0.28),
    )
    stripe.fill.solid()
    stripe.fill.fore_color.rgb = accent
    stripe.line.fill.background()
    _text(
        slide,
        x + 0.18,
        y + 0.12,
        width - 0.30,
        0.38,
        title,
        size=15,
        color=NAVY,
        bold=True,
    )
    _text(
        slide,
        x + 0.18,
        y + 0.55,
        width - 0.34,
        height - 0.65,
        body,
        size=body_size,
        valign=MSO_ANCHOR.TOP,
    )


def _slide(prs: Presentation, title: str, page: int):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = PALE
    _text(slide, 0.58, 0.25, 12.0, 0.6, title, size=24, color=NAVY, bold=True)
    accent = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE,
        Inches(0.60),
        Inches(1.05),
        Inches(0.75),
        Inches(0.05),
    )
    accent.fill.solid()
    accent.fill.fore_color.rgb = TEAL
    accent.line.fill.background()
    _text(
        slide,
        0.58,
        7.12,
        11.6,
        0.2,
        "IMAGE INPAINTING · BENCHMARK MỞ RỘNG 2.500 ẢNH",
        size=8.5,
        color=MUTED,
    )
    _text(
        slide,
        12.15,
        7.10,
        0.6,
        0.2,
        f"{page:02d}",
        size=9,
        color=MUTED,
        align=PP_ALIGN.RIGHT,
    )
    return slide


def _quality_chart(summary: dict[str, dict[str, float]], destination: Path) -> Path:
    labels = [METHOD_LABELS[name] for name in METHODS]
    fig, axes = plt.subplots(1, 2, figsize=(11.0, 4.6), dpi=180)
    for axis, key, title, maximum in (
        (axes[0], "mean_masked_psnr_db", "PSNR vùng mask (dB)", None),
        (axes[1], "mean_masked_ssim", "SSIM vùng mask", 1.0),
    ):
        values = [summary[name][key] for name in METHODS]
        bars = axis.barh(labels, values, color=COLORS, height=0.58)
        axis.invert_yaxis()
        axis.set_title(title, fontsize=14, fontweight="bold", color="#142A42")
        axis.grid(axis="x", alpha=0.2)
        axis.set_axisbelow(True)
        axis.set_xlim(0, maximum or max(values) * 1.25)
        for bar, value in zip(bars, values):
            axis.text(
                value + axis.get_xlim()[1] * 0.012,
                bar.get_y() + bar.get_height() / 2,
                _number(value, 3),
                va="center",
                fontsize=8.5,
                color="#243445",
            )
    fig.suptitle("Trung bình trên cùng 2.500 ảnh và mask", fontsize=16, color="#142A42")
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(destination, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return destination


def _runtime_chart(summary: dict[str, dict[str, float]], destination: Path) -> Path:
    labels = [METHOD_LABELS[name] for name in METHODS]
    values = [summary[name]["mean_seconds"] for name in METHODS]
    fig, axis = plt.subplots(figsize=(8.5, 4.4), dpi=180)
    bars = axis.barh(labels, values, color=COLORS, height=0.6)
    axis.invert_yaxis()
    axis.set_xscale("log")
    axis.set_xlabel("Giây / ảnh · trục log")
    axis.set_title("Thời gian forward trung bình trên CPU", fontsize=15, color="#142A42")
    axis.grid(axis="x", which="both", alpha=0.2)
    axis.set_axisbelow(True)
    for bar, value in zip(bars, values):
        axis.text(
            value * 1.15,
            bar.get_y() + bar.get_height() / 2,
            f"{value:.3f} s",
            va="center",
            fontsize=9,
            color="#243445",
        )
    fig.tight_layout()
    fig.savefig(destination, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return destination


def _training_chart(
    general: dict[str, Any],
    wall: dict[str, Any],
    destination: Path,
) -> Path:
    labels = ("Fine-tune 2.500 ảnh", "Fine-tune thêm ảnh tường")
    psnr_delta = [
        general["after"]["masked_psnr_db"] - general["before"]["masked_psnr_db"],
        wall["after"]["masked_psnr_db"] - wall["before"]["masked_psnr_db"],
    ]
    ssim_delta = [
        general["after"]["masked_ssim"] - general["before"]["masked_ssim"],
        wall["after"]["masked_ssim"] - wall["before"]["masked_ssim"],
    ]
    fig, axes = plt.subplots(1, 2, figsize=(9.0, 3.8), dpi=180)
    for axis, values, title, color in (
        (axes[0], psnr_delta, "Δ PSNR mask (dB)", "#306CAA"),
        (axes[1], ssim_delta, "Δ SSIM mask", "#1B916F"),
    ):
        bars = axis.barh(labels, values, color=color, height=0.52)
        axis.invert_yaxis()
        axis.axvline(0, color="#243445", linewidth=0.8)
        axis.set_title(title, fontsize=13, fontweight="bold", color="#142A42")
        axis.grid(axis="x", alpha=0.2)
        axis.set_axisbelow(True)
        for bar, value in zip(bars, values):
            axis.text(
                value + (max(abs(v) for v in values) or 1) * 0.04,
                bar.get_y() + bar.get_height() / 2,
                f"{value:+.4f}",
                va="center",
                fontsize=9,
                color="#243445",
            )
    fig.tight_layout()
    fig.savefig(destination, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return destination


def _table(slide, rows: list[list[str]], x: float, y: float, w: float, h: float) -> None:
    table = slide.shapes.add_table(
        len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w), Inches(h)
    ).table
    widths = [w * 0.36, w * 0.20, w * 0.44]
    for index, width in enumerate(widths):
        table.columns[index].width = Inches(width)
    for row_index, row in enumerate(rows):
        for column_index, value in enumerate(row):
            cell = table.cell(row_index, column_index)
            cell.text = value
            cell.fill.solid()
            cell.fill.fore_color.rgb = NAVY if row_index == 0 else WHITE
            for paragraph in cell.text_frame.paragraphs:
                paragraph.font.name = FONT
                paragraph.font.size = Pt(9.5 if row_index else 10)
                paragraph.font.bold = row_index == 0
                paragraph.font.color.rgb = WHITE if row_index == 0 else INK


def build_presentation() -> Path:
    summary_rows = _read_csv(RESULTS / "summary.csv")
    summary = {
        row["method"]: {
            "successful_cases": int(row["successful_cases"]),
            "failed_cases": int(row["failed_cases"]),
            "mean_seconds": float(row["mean_seconds"]),
            "mean_masked_psnr_db": float(row["mean_masked_psnr_db"]),
            "mean_masked_ssim": float(row["mean_masked_ssim"]),
        }
        for row in summary_rows
    }
    if set(summary) != set(METHODS):
        raise ValueError(f"Tập phương pháp kết quả không như mong đợi: {sorted(summary)}")
    with (RESULTS / "paired_deltas.json").open(encoding="utf-8") as stream:
        paired = json.load(stream)
    with (DATASET / "dataset_info.json").open(encoding="utf-8") as stream:
        dataset_info = json.load(stream)
    with FINETUNE_2500.open(encoding="utf-8") as stream:
        general_finetune = json.load(stream)
    with FINETUNE_WALL.open(encoding="utf-8") as stream:
        wall_finetune = json.load(stream)
    with FINETUNE_COMPARISON.open(encoding="utf-8") as stream:
        finetune_comparison = json.load(stream)

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    with tempfile.TemporaryDirectory(prefix="inpainting-2500-slides-") as temp_name:
        chart_dir = Path(temp_name)
        quality_chart = _quality_chart(summary, chart_dir / "quality.png")
        runtime_chart = _runtime_chart(summary, chart_dir / "runtime.png")
        training_chart = _training_chart(
            general_finetune,
            wall_finetune,
            chart_dir / "training.png",
        )

        # 1. Cover
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = NAVY
        _text(
            slide,
            0.82,
            1.05,
            11.4,
            1.35,
            "ĐÁNH GIÁ MỞ RỘNG\nIMAGE INPAINTING",
            size=32,
            color=WHITE,
            bold=True,
            align=PP_ALIGN.CENTER,
        )
        _text(
            slide,
            1.0,
            3.05,
            11.1,
            1.1,
            "2.500 ảnh validation độc lập · Telea · Navier–Stokes · LaMa",
            size=20,
            color=RGBColor(180, 226, 218),
            align=PP_ALIGN.CENTER,
        )
        _text(
            slide,
            1.2,
            5.2,
            10.8,
            0.72,
            "So sánh có kiểm soát cùng ảnh, cùng mask và cùng reference sạch",
            size=15,
            color=WHITE,
            align=PP_ALIGN.CENTER,
        )
        _text(
            slide,
            1.2,
            6.28,
            10.8,
            0.4,
            "Vũ Văn Nam · 20230254",
            size=12,
            color=RGBColor(180, 226, 218),
            align=PP_ALIGN.CENTER,
        )

        # 2. Dataset and split
        slide = _slide(prs, "Nguồn dữ liệu và cách tách tập", 2)
        _card(
            slide,
            0.7,
            1.42,
            5.8,
            2.0,
            "Benchmark held-out · 2.500 ảnh",
            "Open Images validation, tải theo seed 2026.\n"
            "Metadata ghi CC BY 2.0, trang nguồn và tác giả; cần ghi công khi tái sử dụng.\n"
            "Số dòng manifest: 2.500.",
            accent=BLUE,
            body_size=12,
        )
        _card(
            slide,
            6.78,
            1.42,
            5.8,
            2.0,
            "Fine-tuning và đóng góp dữ liệu",
            "Tập Open Images train 2.500 ảnh dùng để fine-tune LaMa, tách khỏi validation benchmark.\n"
            "Ngoài ra, người học sưu tầm 150 ảnh tường từ Openverse để fine-tune tiếp LaMa.",
            accent=GREEN,
            body_size=12,
        )
        _card(
            slide,
            0.7,
            3.72,
            11.88,
            1.65,
            "Nguyên tắc chống rò rỉ dữ liệu",
            "Validation 2.500 ảnh chỉ dùng đánh giá cuối; không dùng để huấn luyện hoặc chọn checkpoint. "
            "Tên ảnh validation không giao với manifest Open Images train. Mỗi ảnh/mask tạo ra một case "
            "ghép cặp giữa các phương pháp.",
            accent=ORANGE,
            body_size=13,
        )
        _text(
            slide,
            0.86,
            5.70,
            11.6,
            0.65,
            f"Open Images validation · {dataset_info.get('image_count', 2500):,} ảnh · seed 2026 · "
            "CC BY 2.0 theo metadata",
            size=12,
            color=MUTED,
            align=PP_ALIGN.CENTER,
        )

        # 3. Algorithms
        slide = _slide(prs, "Ba thuật toán, năm điều kiện so sánh", 3)
        cards = (
            (
                "Telea",
                "OpenCV Fast Marching; nội suy cục bộ từ biên mask. Rất nhanh, phù hợp lỗ nhỏ. Không có weights để train.",
                BLUE,
            ),
            (
                "Navier–Stokes",
                "OpenCV lan truyền cấu trúc theo hướng gradient/PDE. Có thể nối nét mảnh; không học ngữ nghĩa.",
                ORANGE,
            ),
            (
                "LaMa",
                "Mạng học sâu với Fourier convolutions, khai thác ngữ cảnh rộng. So sánh pretrained, fine-tune 2.500 ảnh và fine-tune thêm 150 ảnh tường.",
                GREEN,
            ),
        )
        for index, (title, body, color) in enumerate(cards):
            _card(
                slide,
                0.7 + index * 4.08,
                1.55,
                3.82,
                3.65,
                title,
                body,
                accent=color,
                body_size=13,
            )
        _text(
            slide,
            0.90,
            5.62,
            11.5,
            0.72,
            "Telea và Navier–Stokes là baseline cố định. Chỉ LaMa có checkpoint để fine-tune; "
            "năm hàng kết quả là 2 thuật toán cổ điển + 3 trạng thái LaMa.",
            size=13,
            color=NAVY,
            bold=True,
            align=PP_ALIGN.CENTER,
        )

        # 4. Preprocessing flow
        slide = _slide(prs, "Tiền xử lý và luồng benchmark", 4)
        flow = (
            ("Ảnh sạch", "Đọc ảnh + sửa hướng EXIF\nchuyển RGB"),
            ("Chuẩn hóa", "Center-fit/crop\n256 × 256"),
            ("Mask", "Brush 4 nét\nseed cố định"),
            ("Khôi phục", "Telea / NS: input đen + mask\nLaMa: reference + mask"),
            ("Chấm điểm", "So với reference\nPSNR / SSIM"),
        )
        gap = 0.22
        width = (11.9 - gap * (len(flow) - 1)) / len(flow)
        for index, (title, body) in enumerate(flow):
            x = 0.72 + index * (width + gap)
            _card(
                slide,
                x,
                1.65,
                width,
                2.15,
                f"{index + 1}. {title}",
                body,
                accent=(BLUE, TEAL, ORANGE, GREEN, NAVY)[index],
                body_size=10.6,
            )
        _card(
            slide,
            0.74,
            4.18,
            5.78,
            1.48,
            "Metric vùng mask",
            "Chấm chất lượng ở vùng bị khuyết, nơi thuật toán phải tái tạo nội dung; đây là số liệu chính.",
            accent=TEAL,
            body_size=12,
        )
        _card(
            slide,
            6.78,
            4.18,
            5.78,
            1.48,
            "Giữ nguyên vùng không mask",
            "Ghép pixel reference ngoài mask trước khi tính metric để đo chất lượng phục hồi, không phạt vùng vốn còn nguyên.",
            accent=GREEN,
            body_size=12,
        )
        _text(
            slide,
            0.92,
            5.95,
            11.4,
            0.55,
            "Một ảnh → một mask xác định → 5 phương pháp; seed và tiền xử lý được ghi trong experiment.json.",
            size=11.5,
            color=MUTED,
            align=PP_ALIGN.CENTER,
        )

        # 5. Quality results
        slide = _slide(prs, "Kết quả chất lượng trên 2.500 ảnh", 5)
        slide.shapes.add_picture(
            str(quality_chart),
            Inches(0.48),
            Inches(1.30),
            width=Inches(8.7),
        )
        rows = [["Phương pháp", "N", "PSNR mask / SSIM"]]
        for method in METHODS:
            values = summary[method]
            rows.append(
                [
                    METHOD_LABELS[method],
                    f"{values['successful_cases']}/{values['successful_cases'] + values['failed_cases']}",
                    f"{_number(values['mean_masked_psnr_db'])} dB / "
                    f"{_number(values['mean_masked_ssim'], 4)}",
                ]
            )
        _table(slide, rows, 9.12, 1.70, 3.72, 3.42)
        _card(
            slide,
            9.12,
            5.34,
            3.72,
            1.05,
            "Cách đọc",
            "PSNR/SSIM cao hơn tốt hơn; ưu tiên so sánh vùng mask.",
            accent=TEAL,
            body_size=10.5,
        )
        _text(
            slide,
            0.80,
            6.38,
            11.7,
            0.35,
            "12.500 lượt thành công (2.500 ảnh × 5 điều kiện); cùng reference và cùng bộ mask.",
            size=10.5,
            color=MUTED,
            align=PP_ALIGN.CENTER,
        )

        # 6. Runtime and paired comparisons
        slide = _slide(prs, "Tốc độ và so sánh theo cặp", 6)
        slide.shapes.add_picture(
            str(runtime_chart),
            Inches(0.42),
            Inches(1.37),
            width=Inches(6.45),
        )
        baseline = paired["baseline"]
        comparisons = paired["comparisons"]
        rows = [["So với LaMa + 2.500", "Δ PSNR (CI 95%)", "Δ SSIM (CI 95%)"]]
        for method in METHODS:
            if method == baseline:
                continue
            psnr = comparisons[method]["masked_psnr_db"]
            ssim = comparisons[method]["masked_ssim"]
            rows.append(
                [
                    METHOD_LABELS[method],
                    f"{_number(psnr['mean_delta'])} "
                    f"[{_number(psnr['ci95_t'][0])}; {_number(psnr['ci95_t'][1])}]",
                    f"{_number(ssim['mean_delta'], 4)} "
                    f"[{_number(ssim['ci95_t'][0], 4)}; {_number(ssim['ci95_t'][1], 4)}]",
                ]
            )
        _table(slide, rows, 6.92, 1.56, 5.92, 3.72)
        _card(
            slide,
            6.92,
            5.53,
            5.92,
            0.98,
            "Kết luận thống kê",
            "CI 95% chứa 0 → chưa đủ bằng chứng về khác biệt trung bình đáng tin cậy.",
            accent=ORANGE,
            body_size=10.5,
        )
        _text(
            slide,
            0.78,
            6.15,
            5.95,
            0.65,
            "Thời gian là forward pass đã warm-up; loại trừ nạp model, tiền xử lý, tính metric và khởi động CLI.",
            size=10.5,
            color=MUTED,
            align=PP_ALIGN.CENTER,
        )

        # 7. Contributions and limitations
        slide = _slide(prs, "Đóng góp và kết luận", 7)
        _card(
            slide,
            0.72,
            1.46,
            5.78,
            3.72,
            "Đóng góp của người học",
            "• Sưu tầm, sàng lọc và ghi manifest cho 150 ảnh tường.\n"
            "• Kết hợp Telea, Navier–Stokes và LaMa trong cùng luồng xử lý.\n"
            "• Xây dựng pipeline tiền xử lý, tạo mask và benchmark tái lập.\n"
            "• Fine-tune LaMa trên 2.500 ảnh nền rồi thử bổ sung ảnh tường.\n"
            "• Đánh giá trên tập giữ riêng và báo cáo cả chất lượng lẫn thời gian.",
            accent=BLUE,
            body_size=12,
        )
        _card(
            slide,
            6.78,
            1.46,
            5.78,
            3.72,
            "Kết luận cần trình bày trung thực",
            "• Telea/NS không có trọng số; LaMa là mô hình có thể fine-tune.\n"
            "• Trên benchmark tổng quát 2.500 ảnh, +150 ảnh tăng PSNR khoảng 0,036 dB; CI loại 0 nhưng mức tăng rất nhỏ.\n"
            "• Trên test riêng 23 ảnh tường, CI vẫn chứa 0; chưa chứng minh cải thiện đáng tin cậy cho ảnh tường.\n"
            "• Accuracy/Precision/Recall/F1/confusion matrix không phù hợp trực tiếp "
            "với bài toán tái tạo ảnh; dùng PSNR/SSIM và thời gian.",
            accent=ORANGE,
            body_size=12,
        )
        _text(
            slide,
            0.92,
            5.62,
            11.4,
            0.70,
            "Cùng ảnh + mask giúp so sánh công bằng; mức tăng chất lượng phải được xác nhận bằng paired results, "
            "không chỉ nhìn một ảnh mẫu.",
            size=13,
            color=NAVY,
            bold=True,
            align=PP_ALIGN.CENTER,
        )

        # 8. Training validation changes
        slide = _slide(prs, "Train: kết quả validation trước và sau fine-tune", 8)
        slide.shapes.add_picture(
            str(training_chart),
            Inches(0.52),
            Inches(1.47),
            width=Inches(7.25),
        )
        _card(
            slide,
            7.95,
            1.52,
            4.65,
            1.88,
            "Fine-tune nền · 2.500 ảnh",
            f"{general_finetune['training_images']:,} train / "
            f"{general_finetune['validation_images']:,} validation · "
            f"{general_finetune['epochs']} epoch · {general_finetune['image_size']}×"
            f"{general_finetune['image_size']}\n"
            f"PSNR: {_number(general_finetune['before']['masked_psnr_db'])} → "
            f"{_number(general_finetune['after']['masked_psnr_db'])} dB\n"
            f"SSIM: {_number(general_finetune['before']['masked_ssim'], 4)} → "
            f"{_number(general_finetune['after']['masked_ssim'], 4)}",
            accent=BLUE,
            body_size=10.5,
        )
        _card(
            slide,
            7.95,
            3.66,
            4.65,
            1.88,
            "Fine-tune bổ sung · 150 ảnh tường",
            f"{wall_finetune['training_images']} train / "
            f"{wall_finetune['validation_images']} validation · "
            f"{wall_finetune['epochs']} epoch · chọn best epoch "
            f"{wall_finetune['best_epoch']}\n"
            f"PSNR: {_number(wall_finetune['before']['masked_psnr_db'])} → "
            f"{_number(wall_finetune['after']['masked_psnr_db'])} dB\n"
            f"SSIM: {_number(wall_finetune['before']['masked_ssim'], 4)} → "
            f"{_number(wall_finetune['after']['masked_ssim'], 4)}",
            accent=GREEN,
            body_size=10.5,
        )
        _text(
            slide,
            0.82,
            5.86,
            11.8,
            0.88,
            "Hai validation set khác nhau; không so sánh trực tiếp mức tuyệt đối giữa hai giai đoạn.\n"
            "Test tường độc lập "
            f"({finetune_comparison['wall_test']['cases']} ảnh): "
            f"Δ PSNR {_number(finetune_comparison['wall_test']['paired_deltas']['finetuned_2500_to_wall150_best']['masked_psnr_db']['mean_delta'], 4)} dB, "
            f"CI 95% [{_number(finetune_comparison['wall_test']['paired_deltas']['finetuned_2500_to_wall150_best']['masked_psnr_db']['ci95_t'][0], 4)}; "
            f"{_number(finetune_comparison['wall_test']['paired_deltas']['finetuned_2500_to_wall150_best']['masked_psnr_db']['ci95_t'][1], 4)}]; "
            "CI chứa 0 nên chưa chứng minh tăng đáng tin cậy.",
            size=10.5,
            color=NAVY,
            align=PP_ALIGN.CENTER,
        )

    prs.save(OUTPUT)
    return OUTPUT


if __name__ == "__main__":
    print(build_presentation())
