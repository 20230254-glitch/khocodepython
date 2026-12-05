"""Build a Vietnamese presentation from the verified 500-image benchmark."""

from __future__ import annotations

import csv
import json
import tempfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "dataset" / "open_images_500"
RESULTS = ROOT / "results" / "open_images_500"
WALL_DATASET = ROOT / "dataset" / "wall_photos_openverse_150" / "curated"
FINETUNE_2500 = ROOT / "results" / "lama_finetune_2500" / "summary.json"
WALL_FINETUNE = ROOT / "results" / "lama_finetune_wall150_best"
OUTPUT = ROOT / "Thuyet_trinh_Inpainting_LaMa_wall150_dong_gop.pptx"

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
METHOD_COLORS = {
    "Telea": "#306CAA",
    "Navier-Stokes": "#E28A34",
    "LaMa": "#1B916F",
}


def _set_background(slide, color: RGBColor) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def _text(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    value: str,
    *,
    size: float = 16,
    color: RGBColor = INK,
    bold: bool = False,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    valign: MSO_ANCHOR = MSO_ANCHOR.MIDDLE,
    margin: float = 0.04,
) -> None:
    shape = slide.shapes.add_textbox(
        Inches(x), Inches(y), Inches(w), Inches(h)
    )
    frame = shape.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.margin_left = Inches(margin)
    frame.margin_right = Inches(margin)
    frame.margin_top = Inches(margin)
    frame.margin_bottom = Inches(margin)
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


def _vn(value: float, digits: int = 3) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def _box(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    *,
    fill: RGBColor = WHITE,
    line: RGBColor = LINE,
    radius: bool = True,
) -> None:
    shape = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE,
        Inches(x),
        Inches(y),
        Inches(w),
        Inches(h),
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    shape.line.color.rgb = line
    shape.line.width = Pt(0.8)


def _card(
    slide,
    x: float,
    y: float,
    w: float,
    h: float,
    title: str,
    body: str,
    *,
    accent: RGBColor = TEAL,
    title_size: float = 16,
    body_size: float = 12.5,
    fill: RGBColor = WHITE,
) -> None:
    _box(slide, x, y, w, h, fill=fill)
    stripe = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE,
        Inches(x),
        Inches(y + 0.14),
        Inches(0.055),
        Inches(h - 0.28),
    )
    stripe.fill.solid()
    stripe.fill.fore_color.rgb = accent
    stripe.line.fill.background()
    _text(
        slide,
        x + 0.18,
        y + 0.12,
        w - 0.32,
        0.38,
        title,
        size=title_size,
        color=NAVY,
        bold=True,
    )
    _text(
        slide,
        x + 0.18,
        y + 0.53,
        w - 0.34,
        h - 0.63,
        body,
        size=body_size,
        color=INK,
        valign=MSO_ANCHOR.TOP,
    )


def _base_slide(prs: Presentation, section: str, title: str, page: int):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    _set_background(slide, PALE)
    _text(slide, 0.58, 0.20, 10.5, 0.25, section.upper(), size=10, color=TEAL, bold=True)
    _text(slide, 0.55, 0.48, 12.2, 0.62, title, size=25, color=NAVY, bold=True)
    accent = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(0.58), Inches(1.16), Inches(0.75), Inches(0.045)
    )
    accent.fill.solid()
    accent.fill.fore_color.rgb = TEAL
    accent.line.fill.background()
    _text(
        slide,
        0.58,
        7.12,
        10.8,
        0.18,
        "IMAGE INPAINTING  ·  ĐỒ ÁN XỬ LÝ ẢNH  ·  N06",
        size=8.5,
        color=MUTED,
    )
    _text(
        slide,
        12.20,
        7.10,
        0.55,
        0.2,
        f"{page:02d}",
        size=9,
        color=MUTED,
        align=PP_ALIGN.RIGHT,
    )
    return slide


def _notes(slide, value: str) -> None:
    slide.notes_slide.notes_text_frame.text = value


def _flow(
    slide,
    items: list[tuple[str, str]],
    y: float,
    *,
    x: float = 0.62,
    total_width: float = 12.05,
    box_height: float = 1.56,
    title_size: float = 13.5,
    body_size: float = 11.5,
    accent: RGBColor = TEAL,
) -> None:
    gap = 0.34
    box_width = (total_width - gap * (len(items) - 1)) / len(items)
    for index, (title, body) in enumerate(items):
        left = x + index * (box_width + gap)
        _box(slide, left, y, box_width, box_height, fill=WHITE)
        _text(
            slide,
            left + 0.09,
            y + 0.10,
            box_width - 0.18,
            0.34,
            f"{index + 1:02d}  {title}",
            size=title_size,
            color=accent,
            bold=True,
            align=PP_ALIGN.CENTER,
        )
        _text(
            slide,
            left + 0.11,
            y + 0.52,
            box_width - 0.22,
            box_height - 0.62,
            body,
            size=body_size,
            color=INK,
            align=PP_ALIGN.CENTER,
            valign=MSO_ANCHOR.TOP,
        )
        if index < len(items) - 1:
            _text(
                slide,
                left + box_width,
                y + box_height / 2 - 0.22,
                gap,
                0.42,
                "→",
                size=23,
                color=accent,
                bold=True,
                align=PP_ALIGN.CENTER,
            )


def _add_image_fit(slide, path: Path, x: float, y: float, w: float, h: float) -> None:
    with Image.open(path) as image:
        width, height = image.size
    scale = min(w / width, h / height)
    scaled_w, scaled_h = width * scale, height * scale
    slide.shapes.add_picture(
        str(path),
        Inches(x + (w - scaled_w) / 2),
        Inches(y + (h - scaled_h) / 2),
        width=Inches(scaled_w),
        height=Inches(scaled_h),
    )


def _add_table(slide, rows, x, y, w, h, widths, font_size=11):
    table = slide.shapes.add_table(
        len(rows), len(widths), Inches(x), Inches(y), Inches(w), Inches(h)
    ).table
    for index, width in enumerate(widths):
        table.columns[index].width = Inches(width)
    for row_index, row in enumerate(rows):
        for column_index, value in enumerate(row):
            cell = table.cell(row_index, column_index)
            cell.text = str(value)
            cell.margin_left = Inches(0.07)
            cell.margin_right = Inches(0.07)
            cell.margin_top = Inches(0.035)
            cell.margin_bottom = Inches(0.035)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            cell.fill.fore_color.rgb = NAVY if row_index == 0 else (
                WHITE if row_index % 2 else RGBColor(235, 241, 245)
            )
            for paragraph in cell.text_frame.paragraphs:
                paragraph.font.name = FONT
                paragraph.font.size = Pt(font_size if row_index else font_size - 0.5)
                paragraph.font.bold = row_index == 0
                paragraph.font.color.rgb = WHITE if row_index == 0 else INK
    return table


def _load_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def _make_charts(summary: dict[str, dict[str, float]], chart_dir: Path) -> tuple[Path, Path]:
    methods = ["Telea", "Navier-Stokes", "LaMa"]
    colors = [METHOD_COLORS[name] for name in methods]
    labels = ["Telea", "Navier–Stokes", "LaMa pretrained"]

    quality_path = chart_dir / "quality.png"
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.0), dpi=180)
    for axis, key, title, xlabel, maximum in (
        (
            axes[0],
            "mean_masked_psnr_db_finite",
            "PSNR vùng mask",
            "dB (cao hơn tốt hơn)",
            35,
        ),
        (
            axes[1],
            "mean_masked_ssim",
            "SSIM vùng mask",
            "điểm (gần 1 tốt hơn)",
            1.0,
        ),
    ):
        values = [summary[name][key] for name in methods]
        bars = axis.barh(labels, values, color=colors, height=0.56)
        axis.invert_yaxis()
        axis.set_title(title, fontsize=14, fontweight="bold", color="#142A42")
        axis.set_xlabel(xlabel, fontsize=10)
        axis.set_xlim(0, maximum)
        axis.grid(axis="x", alpha=0.2)
        axis.set_axisbelow(True)
        for bar, value in zip(bars, values):
            axis.text(
                value + maximum * 0.015,
                bar.get_y() + bar.get_height() / 2,
                f"{value:.3f}" if maximum == 1.0 else f"{value:.2f}",
                va="center",
                fontsize=10,
                color="#243445",
            )
    fig.suptitle("Chất lượng khôi phục trong vùng cần lấp", fontsize=16, color="#142A42")
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    fig.savefig(quality_path, bbox_inches="tight", facecolor="white")
    plt.close(fig)

    runtime_path = chart_dir / "runtime.png"
    fig, axis = plt.subplots(figsize=(8.0, 4.2), dpi=180)
    times = [summary[name]["mean_seconds"] for name in methods]
    bars = axis.barh(labels, times, color=colors, height=0.55)
    axis.invert_yaxis()
    axis.set_xscale("log")
    axis.set_xlabel("Giây / ảnh (trục log)", fontsize=11)
    axis.set_title("Thời gian trung bình trên CPU", fontsize=15, fontweight="bold", color="#142A42")
    axis.grid(axis="x", which="both", alpha=0.2)
    axis.set_axisbelow(True)
    for bar, value in zip(bars, times):
        axis.text(
            value * 1.18,
            bar.get_y() + bar.get_height() / 2,
            f"{value:.3f} s",
            va="center",
            fontsize=10,
            color="#243445",
        )
    fig.tight_layout()
    fig.savefig(runtime_path, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return quality_path, runtime_path


def _make_finetune_charts(
    summary_2500: dict,
    summary_wall: dict,
    comparison: dict,
    chart_dir: Path,
) -> tuple[Path, Path, Path]:
    stage_labels = ["2.500 ảnh", "150 ảnh tường"]
    psnr_gains = [
        summary_2500["after"]["masked_psnr_db"] - summary_2500["before"]["masked_psnr_db"],
        summary_wall["after"]["masked_psnr_db"] - summary_wall["before"]["masked_psnr_db"],
    ]
    ssim_gains = [
        summary_2500["after"]["masked_ssim"] - summary_2500["before"]["masked_ssim"],
        summary_wall["after"]["masked_ssim"] - summary_wall["before"]["masked_ssim"],
    ]
    validation_path = chart_dir / "finetune_validation.png"
    fig, axes = plt.subplots(1, 2, figsize=(9.5, 3.8), dpi=180)
    for axis, values, title, ylabel, fmt, color in (
        (axes[0], psnr_gains, "PSNR vùng mask", "Δ dB", "{:+.3f}", "#306CAA"),
        (axes[1], ssim_gains, "SSIM vùng mask", "Δ điểm", "{:+.5f}", "#1B916F"),
    ):
        bars = axis.bar(stage_labels, values, color=color, width=0.58)
        axis.set_title(title, fontsize=13, fontweight="bold", color="#142A42")
        axis.set_ylabel(ylabel)
        axis.grid(axis="y", alpha=0.2)
        axis.set_axisbelow(True)
        axis.set_ylim(min(0, min(values) * 1.15), max(values) * 1.25 + 1e-8)
        for bar, value in zip(bars, values):
            axis.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height(),
                fmt.format(value),
                ha="center",
                va="bottom",
                fontsize=9,
            )
    fig.suptitle(
        "Mức thay đổi trên validation của từng giai đoạn",
        fontsize=15,
        color="#142A42",
    )
    fig.text(
        0.5,
        0.015,
        "Mỗi cột là sau − trước trên validation riêng của giai đoạn đó.",
        ha="center",
        fontsize=9,
        color="#5B6C7C",
    )
    fig.tight_layout(rect=(0, 0.07, 1, 0.91))
    fig.savefig(validation_path, bbox_inches="tight", facecolor="white")
    plt.close(fig)

    wall_path = chart_dir / "wall_test_metrics.png"
    wall_models = comparison["wall_test"]["models"]
    wall_labels = ["Pretrained", "2.500 ảnh", "2.500 + tường"]
    wall_keys = ["pretrained", "finetuned_2500", "wall150_best"]
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.0), dpi=180)
    for axis, metric, title, maximum, fmt in (
        (axes[0], "masked_psnr_db", "PSNR vùng mask (dB)", 25, "{:.3f}"),
        (axes[1], "masked_ssim", "SSIM vùng mask", 0.8, "{:.4f}"),
    ):
        values = [wall_models[key][metric] for key in wall_keys]
        bars = axis.bar(wall_labels, values, color=["#306CAA", "#E28A34", "#1B916F"])
        axis.set_title(title, fontsize=12, fontweight="bold", color="#142A42")
        axis.set_ylim(0, maximum)
        axis.tick_params(axis="x", labelrotation=12)
        axis.grid(axis="y", alpha=0.2)
        axis.set_axisbelow(True)
        for bar, value in zip(bars, values):
            axis.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height() + maximum * 0.015,
                fmt.format(value),
                ha="center",
                fontsize=8.5,
            )
    fig.suptitle("Test tường độc lập · 23 ảnh", fontsize=15, color="#142A42")
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    fig.savefig(wall_path, bbox_inches="tight", facecolor="white")
    plt.close(fig)

    general_path = chart_dir / "general_test_metrics.png"
    general_models = comparison["general_test"]["models"]
    general_labels = ["Pretrained", "2.500 ảnh", "Tường · 1 epoch", "Tường · best"]
    general_keys = [
        "pretrained",
        "finetuned_2500",
        "wall150_previous_final",
        "wall150_best",
    ]
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.0), dpi=180)
    for axis, metric, title, maximum, fmt in (
        (axes[0], "masked_psnr_db", "PSNR vùng mask (dB)", 25, "{:.3f}"),
        (axes[1], "masked_ssim", "SSIM vùng mask", 0.8, "{:.4f}"),
    ):
        values = [general_models[key][metric] for key in general_keys]
        bars = axis.bar(
            general_labels,
            values,
            color=["#306CAA", "#E28A34", "#85A9C9", "#1B916F"],
        )
        axis.set_title(title, fontsize=12, fontweight="bold", color="#142A42")
        axis.set_ylim(0, maximum)
        axis.tick_params(axis="x", labelrotation=14, labelsize=8)
        axis.grid(axis="y", alpha=0.2)
        axis.set_axisbelow(True)
        for bar, value in zip(bars, values):
            axis.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height() + maximum * 0.015,
                fmt.format(value),
                ha="center",
                fontsize=8,
            )
    fig.suptitle("Test tổng quát · cùng 100 ảnh và mask", fontsize=15, color="#142A42")
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    fig.savefig(general_path, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return validation_path, wall_path, general_path


def build_presentation() -> Path:
    summary_rows = _load_csv(RESULTS / "summary.csv")
    summary = {
        row["method"]: {
            key: float(row[key])
            for key in (
                "mean_seconds",
                "mean_psnr_db_finite",
                "mean_ssim",
                "mean_masked_psnr_db_finite",
                "mean_masked_ssim",
            )
        }
        for row in summary_rows
    }
    manifest = _load_csv(DATASET / "manifest.csv")
    result_rows = _load_csv(RESULTS / "results.csv")
    summary_2500 = json.loads(FINETUNE_2500.read_text(encoding="utf-8"))
    summary_wall = json.loads(
        (WALL_FINETUNE / "summary.json").read_text(encoding="utf-8")
    )
    finetune_comparison = json.loads(
        (WALL_FINETUNE / "comparison.json").read_text(encoding="utf-8")
    )
    wall_collection = json.loads(
        (WALL_DATASET / "collection_report.json").read_text(encoding="utf-8")
    )
    sample_case = Path(RESULTS / result_rows[0]["case_directory"])
    sample_row = next(
        row
        for row in result_rows
        if row["case_directory"] == result_rows[0]["case_directory"]
        and row["method"] == "LaMa"
    )
    sample_manifest = next(
        row for row in manifest if row["filename"] == result_rows[0]["filename"]
    )
    coverage_rows = [
        float(row["mask_coverage_percent"])
        for row in result_rows
        if row["method"] == "Telea"
    ]
    mean_coverage = float(np.mean(coverage_rows))
    min_coverage = min(coverage_rows)
    max_coverage = max(coverage_rows)

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    with tempfile.TemporaryDirectory(prefix="inpainting-slides-") as temp_name:
        chart_dir = Path(temp_name)
        quality_chart, runtime_chart = _make_charts(summary, chart_dir)
        validation_chart, wall_test_chart, general_test_chart = (
            _make_finetune_charts(
                summary_2500,
                summary_wall,
                finetune_comparison,
                chart_dir,
            )
        )

        # 1. Cover
        slide = prs.slides.add_slide(blank)
        _set_background(slide, NAVY)
        accent = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(0.18), Inches(7.5)
        )
        accent.fill.solid()
        accent.fill.fore_color.rgb = TEAL
        accent.line.fill.background()
        _text(slide, 0.75, 0.73, 7.4, 0.42, "ĐỒ ÁN XỬ LÝ ẢNH  ·  N06", size=13, color=RGBColor(108, 209, 195), bold=True)
        _text(slide, 0.72, 1.45, 7.6, 1.4, "KHÔI PHỤC ẢNH\nIMAGE INPAINTING", size=32, color=WHITE, bold=True)
        _text(
            slide,
            0.78,
            3.14,
            7.1,
            0.78,
            "Open Images · bộ ảnh tường em sưu tầm · 3 thuật toán · LaMa fine-tuning",
            size=18,
            color=RGBColor(220, 232, 240),
        )
        _text(slide, 0.78, 4.65, 7.0, 0.86, "Vũ Văn Nam  ·  20230254", size=14, color=WHITE)
        _box(slide, 8.65, 1.28, 3.75, 4.9, fill=RGBColor(28, 58, 81), line=RGBColor(63, 94, 116))
        _text(slide, 9.02, 1.65, 3.0, 0.5, "TỪ ẢNH ĐẾN KẾT QUẢ", size=13, color=RGBColor(140, 220, 207), bold=True, align=PP_ALIGN.CENTER)
        _flow(
            slide,
            [("ẢNH", "ảnh sạch / ảnh khuyết"), ("MASK", "chỉ vùng cần tái tạo"), ("INPAINT", "Telea · NS · LaMa")],
            2.45,
            x=8.95,
            total_width=3.15,
            box_height=0.95,
            title_size=10,
            body_size=8.2,
            accent=RGBColor(140, 220, 207),
        )
        _text(slide, 9.08, 4.42, 2.95, 0.75, "500 ảnh benchmark\n150 ảnh tường sưu tầm\nLaMa fine-tune", size=14, color=WHITE, bold=True, align=PP_ALIGN.CENTER)
        _notes(slide, "Mở đầu bằng bài toán inpainting và nhấn mạnh hai phần dữ liệu riêng: benchmark 500 ảnh Open Images để so sánh thuật toán và bộ 150 ảnh tường em sưu tầm từ Openverse để fine-tune LaMa. Trình bày rõ em đóng góp bộ sưu tầm; công cụ AI hỗ trợ tìm kiếm/sàng lọc.")

        # 2. Executive summary
        slide = _base_slide(prs, "Tổng quan", "Đề tài đã làm gì và thực nghiệm cho thấy gì?", 2)
        cards = [
            ("500 ảnh", "Open Images validation\nCC BY 2.0, có manifest", TEAL),
            ("3 phương pháp", "Telea · Navier–Stokes\nLaMa pretrained / fine-tuned", BLUE),
            ("150 ảnh tường", "Em sưu tầm từ Openverse;\nmanifest có license / nguồn", ORANGE),
            ("LaMa fine-tune", "2.500 ảnh nền → 150 ảnh tường;\nchọn best bằng validation", GREEN),
        ]
        for i, (title, body, color) in enumerate(cards):
            _card(slide, 0.62 + i * 3.12, 1.55, 2.86, 1.5, title, body, accent=color, body_size=11.2, title_size=17)
        _card(slide, 0.72, 3.48, 5.85, 2.58, "Kết quả chất lượng", "LaMa đạt PSNR vùng mask 21,017 dB và SSIM 0,668.\nTelea và Navier–Stokes đạt khoảng 19,3 dB và 0,59.\n\nĐây là trung bình trên tập thử nghiệm cụ thể, không phải bảo đảm cho mọi ảnh.", accent=GREEN, body_size=14)
        _card(slide, 6.78, 3.48, 5.78, 2.58, "Kết quả bổ sung", "Trên 23 ảnh tường test, fine-tune thêm chỉ tăng PSNR +0,030 dB; CI 95% vẫn chứa 0.\n\nĐây là đóng góp dữ liệu và một thí nghiệm; chưa thể tuyên bố cải thiện rõ rệt.", accent=ORANGE, body_size=13.2)
        _notes(slide, "Tóm tắt kết quả benchmark 500 ảnh và fine-tune LaMa. Telea/Navier–Stokes không học trọng số. LaMa được fine-tune trước trên 2.500 ảnh và tiếp tục trên 150 ảnh em sưu tầm; trên test tường độc lập, mức tăng so với checkpoint 2.500 ảnh nhỏ và khoảng tin cậy chứa 0.")

        # 3. Problem definition
        slide = _base_slide(prs, "Bài toán", "Inpainting là ước lượng nội dung đã bị mất", 3)
        _flow(slide, [("ẢNH", "có vùng bị hỏng / cần xóa"), ("MASK", "đánh dấu vùng cần phục hồi"), ("KẾT QUẢ", "ước lượng pixel bị thiếu")], 1.72, box_height=1.5, title_size=15, body_size=12)
        _card(slide, 0.74, 3.72, 5.82, 2.06, "Mục tiêu phần mềm", "Tải ảnh → tạo mask → chọn thuật toán → xem và tải ảnh đã khôi phục.\n\nCó thể so sánh 3 cách xử lý trên cùng một input.", accent=TEAL, body_size=14)
        _card(slide, 6.78, 3.72, 5.82, 2.06, "Giới hạn bản chất", "Pixel đã mất không thể biết chính xác nếu không có ảnh gốc.\n\nThuật toán tạo ra một ước lượng hợp lý theo vùng lân cận hoặc ngữ cảnh đã học.", accent=ORANGE, body_size=14)
        _notes(slide, "Giải thích mask là vùng cần thay đổi. Kết quả không phải phép khôi phục thông tin tuyệt đối: ảnh gốc sạch chỉ có khi ta lưu riêng để đánh giá PSNR/SSIM.")

        # 4. Dataset source
        slide = _base_slide(prs, "Nguồn dữ liệu", "Bộ benchmark 500 ảnh: lấy từ đâu và có gì trong manifest?", 4)
        _card(slide, 0.66, 1.48, 3.86, 1.58, "Nguồn tập ảnh", "Open Images validation subset.\nẢnh được tải từ kho ảnh công khai CVDF / S3.", accent=BLUE, body_size=12.5)
        _card(slide, 4.73, 1.48, 3.86, 1.58, "Số lượng / dung lượng", "500 ảnh sạch.\n147,7 MB dữ liệu ảnh đã tải.", accent=TEAL, body_size=13)
        _card(slide, 8.80, 1.48, 3.86, 1.58, "Giấy phép", "500/500 metadata ghi CC BY 2.0.\nCần ghi công tác giả khi sử dụng.", accent=GREEN, body_size=12.5)
        _box(slide, 0.73, 3.36, 11.90, 2.43)
        _text(slide, 1.00, 3.56, 11.3, 0.35, "CÁCH CHỌN VÀ GHI NHẬN NGUỒN", size=13, color=TEAL, bold=True)
        _text(
            slide,
            1.02,
            4.00,
            11.2,
            1.55,
            "• Chọn ngẫu nhiên có seed 2026 từ danh sách ảnh validation.\n"
            "• Chỉ giữ hàng có license CC BY 2.0 và có tác giả / trang ảnh gốc.\n"
            "• Manifest ghi ImageID, tác giả, tiêu đề, URL Flickr, URL ảnh gốc và license.\n"
            "• Nguồn metadata: storage.googleapis.com/openimages/2018_04/validation/validation-images-with-rotation.csv",
            size=13,
            color=INK,
            valign=MSO_ANCHOR.TOP,
        )
        _text(slide, 0.84, 6.03, 11.7, 0.52, "Tệp trong dự án: dataset/open_images_500/manifest.csv  ·  dataset_info.json", size=12, color=MUTED, bold=True)
        _notes(slide, "Trình bày nguồn cụ thể thay vì chỉ nói tải trên mạng. Metadata Open Images validation cung cấp tác giả, tiêu đề, trang Flickr và giấy phép cho từng ảnh; script lọc CC BY 2.0, chọn 500 ảnh bằng seed cố định và lưu manifest. Khi dùng lại ảnh phải ghi công theo CC BY.")

        # 5. Dataset roles
        slide = _base_slide(prs, "Dữ liệu", "Ảnh benchmark và ảnh người dùng có hai vai trò khác nhau", 5)
        _card(slide, 0.76, 1.62, 5.78, 3.50, "Luồng benchmark", "Ảnh sạch Open Images\n→ giữ làm reference\n→ sinh mask và ảnh hỏng tổng hợp\n→ chạy cùng 3 thuật toán\n→ tính PSNR / SSIM.\n\nMục đích: so sánh có kiểm soát.", accent=BLUE, body_size=14)
        _card(slide, 6.78, 1.62, 5.78, 3.50, "Luồng ứng dụng", "Người dùng tải JPG / PNG bất kỳ\n→ tự vẽ mask\n→ chọn thuật toán\n→ xem và tải ảnh kết quả.\n\nẢnh tham chiếu sạch là tùy chọn; thiếu reference thì không tính PSNR / SSIM.", accent=TEAL, body_size=14)
        _text(slide, 1.0, 5.62, 11.3, 0.55, "500 ảnh dùng benchmark; LaMa được fine-tune riêng trên 2.500 ảnh và bộ 150 ảnh tường em sưu tầm.", size=14, color=NAVY, bold=True, align=PP_ALIGN.CENTER)
        _notes(slide, "Tách rõ ba vai trò: 500 ảnh Open Images là benchmark inference; 2.500 ảnh là giai đoạn fine-tune nền cho LaMa; 150 ảnh tường em sưu tầm từ Openverse là giai đoạn fine-tune bổ sung. Ảnh ứng dụng do người dùng tải lên là luồng thứ tư, không tự động trở thành dữ liệu train.")

        # 6. App preprocessing
        slide = _base_slide(prs, "Tiền xử lý ứng dụng", "Khi người dùng tải ảnh lên và tự vẽ mask", 6)
        _flow(
            slide,
            [
                ("Tải ảnh", "JPG / JPEG / PNG"),
                ("Giải mã", "Pillow → NumPy uint8"),
                ("Chuẩn hóa màu", "RGB → BGR cho OpenCV"),
                ("Vẽ trên canvas", "chỉ thu nhỏ phần hiển thị"),
                ("Chuẩn hóa mask", "0 / 255, đúng kích thước ảnh"),
            ],
            1.72,
            box_height=1.62,
            title_size=13,
            body_size=11,
        )
        _card(slide, 0.78, 3.88, 5.75, 1.82, "Ảnh gốc", "Trong UI, ảnh đầu vào không bị resize trước khi khôi phục. Canvas hiển thị tối đa 760×560; tọa độ mask được quy đổi lại về kích thước ảnh.", accent=BLUE, body_size=13)
        _card(slide, 6.78, 3.88, 5.75, 1.82, "Mask", "Trắng 255 = vùng cần khôi phục; đen 0 = vùng giữ nguyên. Hệ thống kiểm tra kích thước mask và bảo toàn pixel ngoài mask.", accent=TEAL, body_size=13)
        _notes(slide, "Đây là phần tiền xử lý em đã triển khai: Pillow đọc ảnh, chuyển sang NumPy uint8, đổi RGB sang BGR cho OpenCV; canvas chỉ co phần xem trước, sau đó mask được đưa về đúng kích thước ảnh và nhị phân hóa.")

        # 7. Benchmark preprocessing
        slide = _base_slide(prs, "Tiền xử lý thực nghiệm", "Tạo input kiểm soát để chấm điểm có ground truth", 7)
        _flow(
            slide,
            [
                ("Ảnh sạch", "Open Images\nreference"),
                ("Resize", "giữ tỉ lệ,\nmax dimension 256"),
                ("Mask brush", "4 nét, seed cố định"),
                ("Ảnh khuyết", "pixel dưới mask = 0"),
                ("Đối chiếu", "reference sạch\n→ PSNR / SSIM"),
            ],
            1.68,
            box_height=1.70,
            title_size=13,
            body_size=11.5,
            accent=BLUE,
        )
        _box(slide, 0.80, 3.88, 11.70, 1.55)
        _text(slide, 1.05, 4.05, 11.2, 0.34, "NGUYÊN TẮC CÔNG BẰNG", size=13, color=TEAL, bold=True)
        _text(slide, 1.05, 4.45, 11.0, 0.73, "Mỗi ảnh chỉ có một mask brush trong lượt chạy này. Cả Telea, Navier–Stokes và LaMa nhận cùng ảnh hỏng + cùng mask.", size=16, color=NAVY, bold=True, align=PP_ALIGN.CENTER)
        _text(slide, 1.0, 5.75, 11.4, 0.55, "Hạn chế: vùng khuyết được tô đen đồng nhất; chưa mô phỏng đầy đủ rách ảnh, nhiễu hay che khuất tự nhiên.", size=12, color=MUTED, align=PP_ALIGN.CENTER)
        _notes(slide, "Mô tả tạo ground truth: ảnh sạch là đáp án tham chiếu; mask được tạo theo seed nên tái lập được; vùng mask được tô đen để làm input thiếu thông tin. Cùng input giúp so sánh thuật toán công bằng.")

        # 8. Masks
        slide = _base_slide(prs, "Mask", "Mask quyết định vùng nào được phép thay đổi", 8)
        sample_mask = sample_case / "mask.png"
        _box(slide, 0.85, 1.54, 4.25, 4.55, fill=WHITE)
        _add_image_fit(slide, sample_mask, 1.72, 1.80, 2.50, 2.50)
        _text(slide, 1.10, 4.54, 3.75, 0.75, "Trắng 255 = inpaint\nĐen 0 = giữ nguyên", size=17, color=NAVY, bold=True, align=PP_ALIGN.CENTER)
        _card(slide, 5.48, 1.62, 6.65, 1.24, "Lượt benchmark 500 ảnh", "Mask brush gồm 4 nét, sinh lại được theo seed 2026.", accent=TEAL, body_size=12.5)
        _card(slide, 5.48, 3.02, 6.65, 1.24, "Độ phủ đo được", f"Trung bình {mean_coverage:.2f}% ảnh; khoảng {min_coverage:.2f}%–{max_coverage:.2f}% trong 500 case.", accent=BLUE, body_size=12.5)
        _card(slide, 5.48, 4.42, 6.65, 1.24, "Ảnh người dùng", "Có thể chọn vẽ tự do hoặc hình chữ nhật; bút 3–60 px, mặc định 20 px.", accent=ORANGE, body_size=12.5)
        _notes(slide, f"Chỉ vùng trắng được thuật toán thay đổi. Trong lượt benchmark này, mask có độ phủ trung bình {mean_coverage:.2f}% với khoảng biến thiên {min_coverage:.2f}% đến {max_coverage:.2f}%. Mask lớn hơn thường làm mất ngữ cảnh.")

        # 9. UI flow
        slide = _base_slide(prs, "Luồng ứng dụng", "Từ ảnh tải lên đến ảnh đã khôi phục", 9)
        _flow(
            slide,
            [
                ("Upload", "ảnh input\n+ reference nếu có"),
                ("Tạo mask", "canvas / brush /\nhình chữ nhật"),
                ("Chọn cách chạy", "Telea / NS /\nLaMa"),
                ("Inference", "OpenCV hoặc\nIOPaint / LaMa"),
                ("Đánh giá", "PSNR / SSIM\nnếu có reference"),
                ("Xuất kết quả", "xem ảnh, tải PNG,\nCSV so sánh"),
            ],
            2.02,
            box_height=1.76,
            title_size=12,
            body_size=10.4,
        )
        _card(slide, 0.86, 4.48, 11.62, 1.36, "Bảo toàn dữ liệu", "Ảnh đầu vào không bị ghi đè. Pixel bên ngoài mask được chép nguyên từ input sang output.", accent=GREEN, body_size=14)
        _notes(slide, "Giải thích luồng Streamlit: tải ảnh, tạo mask trên canvas, điều phối đến thuật toán, tùy chọn so với reference, rồi hiển thị/tải. Khi không có reference, app vẫn chạy nhưng không báo PSNR/SSIM.")

        # 10. Benchmark flow
        slide = _base_slide(prs, "Luồng benchmark", "500 ảnh tạo thành 1.500 lượt so sánh", 10)
        _flow(
            slide,
            [
                ("500 ảnh sạch", "manifest +\nreference"),
                ("500 mask", "một brush mask\nmỗi ảnh"),
                ("3 thuật toán", "cùng input /\ncùng mask"),
                ("1.500 dòng", "results.csv"),
                ("Tổng hợp", "summary.csv +\nexperiment.json"),
            ],
            1.72,
            box_height=1.72,
            title_size=12.5,
            body_size=11,
        )
        _card(slide, 0.82, 4.04, 5.78, 1.48, "Mỗi case lưu", "reference.png · damaged.png · mask.png\nTelea.png · Navier-Stokes.png · LaMa.png", accent=BLUE, body_size=12)
        _card(slide, 6.78, 4.04, 5.78, 1.48, "Kết quả kiểm thử", "500/500 thành công cho mỗi phương pháp.\nMột lượt LaMa timeout được chạy lại thành công.", accent=GREEN, body_size=12)
        _notes(slide, "Nêu rõ 500 ảnh × 1 mask × 3 thuật toán bằng 1.500 hàng kết quả. Tệp experiment.json ghi seed, nguồn và thiết lập; trường hợp LaMa timeout đã chạy lại, sau đó cả ba phương pháp đều có đủ 500 kết quả.")

        # 11. Algorithm overview
        slide = _base_slide(prs, "Thuật toán", "Ba phương pháp khác nhau ở cách suy ra pixel bị thiếu", 11)
        _card(slide, 0.63, 1.55, 3.92, 3.85, "Telea · OpenCV", "Bản chất\nFast Marching: mở rộng từ biên mask vào trong.\n\nĐiểm mạnh\nRất nhanh; phù hợp vùng nhỏ, cấu trúc cục bộ.\n\nGiới hạn\nVùng rộng / texture phức tạp dễ mờ.\n\nHuấn luyện: không.", accent=BLUE, body_size=12)
        _card(slide, 4.71, 1.55, 3.92, 3.85, "Navier–Stokes · OpenCV", "Bản chất\nPDE lan truyền hướng gradient / đường đồng mức.\n\nĐiểm mạnh\nCó thể nối cấu trúc mảnh đi qua vùng hỏng.\n\nGiới hạn\nKhông có ngữ cảnh ngữ nghĩa; vùng lớn khó.\n\nHuấn luyện: không.", accent=ORANGE, body_size=12)
        _card(slide, 8.79, 1.55, 3.92, 3.85, "LaMa · pretrained + fine-tune", "Bản chất\nMạng học sâu Fourier convolutions, dùng ngữ cảnh rộng.\n\nTrong đề tài\nCheckpoint pretrained → fine-tune 2.500 ảnh → tiếp tục với ảnh tường em sưu tầm.\n\nGiới hạn\nChậm trên CPU; masked L1 không phải recipe train LaMa đầy đủ.", accent=GREEN, body_size=11.6)
        _text(slide, 0.88, 5.80, 11.55, 0.48, "Chi tiết từng luồng xử lý ở 3 slide tiếp theo.", size=13, color=MUTED, align=PP_ALIGN.CENTER)
        _notes(slide, "Phân biệt rõ: Telea và Navier–Stokes là phương pháp OpenCV, không có weights để train. LaMa có checkpoint pretrained; trong đề tài, generator được fine-tune bằng masked L1 trên các ảnh sạch và mask tổng hợp, nhưng đây không phải toàn bộ recipe huấn luyện gốc của LaMa. Không nhận công phát minh thuật toán gốc.")

        # 12. Telea flow
        slide = _base_slide(prs, "Luồng thuật toán 1", "Telea: lan truyền biên theo Fast Marching", 12)
        _flow(
            slide,
            [
                ("Biên mask", "Tìm pixel đã biết\nkề vùng thiếu"),
                ("Ưu tiên", "Xếp điểm biên theo\nkhoảng cách tới front"),
                ("Nội suy", "Ước lượng màu từ\nlân cận có trọng số"),
                ("Mở rộng", "Cập nhật front và\nlặp đến hết mask"),
            ],
            1.78,
            box_height=1.82,
            title_size=13,
            body_size=11.5,
            accent=BLUE,
        )
        _card(slide, 0.88, 4.24, 5.45, 1.32, "Đầu vào", "Ảnh BGR/gray + mask 0/255 + radius.", accent=BLUE, body_size=13)
        _card(slide, 6.75, 4.24, 5.45, 1.32, "Đo trên 500 ảnh", f"PSNR mask {summary['Telea']['mean_masked_psnr_db_finite']:.3f} dB · SSIM mask {summary['Telea']['mean_masked_ssim']:.3f} · {summary['Telea']['mean_seconds']:.4f} s/ảnh.", accent=BLUE, body_size=12.5)
        _text(slide, 1.0, 5.88, 11.2, 0.45, "Tham số radius lớn hơn làm thay đổi phạm vi lân cận; tăng không đồng nghĩa luôn tốt hơn.", size=12, color=MUTED, align=PP_ALIGN.CENTER)
        _notes(slide, "Telea dùng Fast Marching để tiến dần từ vùng biên đã biết vào vùng mask; màu mới được ước lượng từ các lân cận. Trình bày đây là nội suy cục bộ nên nhanh, nhưng không biết đối tượng ngữ nghĩa ở xa.")

        # 13. Navier-Stokes flow
        slide = _base_slide(prs, "Luồng thuật toán 2", "Navier–Stokes: lan truyền hướng đường đồng mức", 13)
        _flow(
            slide,
            [
                ("Biên vùng mất", "Xác định gradient\nvà hướng đường nét"),
                ("Hướng dòng", "Ước lượng hướng\nisophote ở biên"),
                ("Lan truyền PDE", "Đẩy thông tin màu /\nhướng vào vùng mask"),
                ("Lặp đến kín", "Nối cấu trúc mảnh\nvà trả ảnh kết quả"),
            ],
            1.78,
            box_height=1.82,
            title_size=13,
            body_size=11.5,
            accent=ORANGE,
        )
        _card(slide, 0.88, 4.24, 5.45, 1.32, "Đầu vào", "Ảnh BGR/gray + mask 0/255 + radius.", accent=ORANGE, body_size=13)
        _card(slide, 6.75, 4.24, 5.45, 1.32, "Đo trên 500 ảnh", f"PSNR mask {summary['Navier-Stokes']['mean_masked_psnr_db_finite']:.3f} dB · SSIM mask {summary['Navier-Stokes']['mean_masked_ssim']:.3f} · {summary['Navier-Stokes']['mean_seconds']:.4f} s/ảnh.", accent=ORANGE, body_size=12.5)
        _text(slide, 1.0, 5.88, 11.2, 0.45, "Có thể nối đường biên / cấu trúc mảnh; không tạo được ngữ cảnh phức tạp từ xa.", size=12, color=MUTED, align=PP_ALIGN.CENTER)
        _notes(slide, "Navier–Stokes mượn ý tưởng dòng chảy: hướng gradient/đường đồng mức từ biên mask được tiếp tục vào phần thiếu. Nó có ích khi cấu trúc mảnh cần nối tiếp, nhưng không học hình dạng tổng thể.")

        # 14. LaMa flow
        slide = _base_slide(prs, "Luồng thuật toán 3", "LaMa: mô hình pretrained suy luận theo ngữ cảnh rộng", 14)
        _flow(
            slide,
            [
                ("Ảnh + mask", "Chuẩn hóa input\ncho IOPaint"),
                ("Mạng LaMa", "Fourier convolutions\nkhai thác ngữ cảnh"),
                ("Dự đoán", "Sinh nội dung hợp lý\ntrong vùng trống"),
                ("Hậu xử lý", "Giữ nguyên pixel\nngoài mask"),
            ],
            1.78,
            box_height=1.82,
            title_size=13,
            body_size=11.5,
            accent=GREEN,
        )
        _card(slide, 0.88, 4.24, 5.45, 1.32, "Luồng chạy ứng dụng",         "Ảnh + mask → checkpoint LaMa → IOPaint inference → ghép lại pixel ngoài mask.", accent=GREEN, body_size=12.4)
        _card(slide, 6.75, 4.24, 5.45, 1.32, "Benchmark 500 ảnh", f"PSNR mask {summary['LaMa']['mean_masked_psnr_db_finite']:.3f} dB · SSIM mask {summary['LaMa']['mean_masked_ssim']:.3f} · {summary['LaMa']['mean_seconds']:.2f} s/ảnh.", accent=GREEN, body_size=12.5)
        _text(slide, 1.0, 5.88, 11.2, 0.45, "Đề tài có fine-tune generator bằng masked L1; không huấn luyện lại toàn bộ recipe LaMa gốc.", size=12, color=MUTED, bold=True, align=PP_ALIGN.CENTER)
        _notes(slide, "Mô tả cả hai chế độ: ứng dụng dùng IOPaint để inference từ checkpoint; script training/fine-tuning gọi TorchScript generator trực tiếp, dùng ảnh sạch và mask để cập nhật weights bằng Adam với masked L1. Máy chạy CPU.")

        # 15. Parameters
        slide = _base_slide(prs, "Tham số", "Tham số trên giao diện và lượt benchmark", 15)
        table_rows = [
            ["Tham số", "Ứng dụng", "Benchmark 500 ảnh"],
            ["Kích thước ảnh", "Giữ ảnh gốc; canvas ≤760×560", "Resize giữ tỉ lệ; cạnh dài tối đa 256 px"],
            ["Brush / mask", "Bút 3–60 px, mặc định 20; tự do / chữ nhật", "Một mask brush / ảnh; 4 nét theo seed"],
            ["Radius", "1–15 px, mặc định 3; chỉ Telea / NS", "3 px cho Telea / NS; LaMa bỏ qua"],
            ["Seed", "Không áp dụng cho nét người dùng", "2026; sinh mask lặp lại được"],
            ["Thiết bị", "LaMa auto / CPU / CUDA", "CPU; môi trường PyTorch không có CUDA"],
            ["Reference", "Tùy chọn; cần cùng kích thước", "Ảnh sạch dùng để tính PSNR / SSIM"],
        ]
        _add_table(slide, table_rows, 0.66, 1.50, 12.02, 4.62, [2.05, 4.60, 5.37], font_size=10.7)
        _text(slide, 0.86, 6.28, 11.8, 0.42, "Thông số khác nhau giữa chạy tương tác và benchmark; không được so sánh tốc độ khi đổi độ phân giải / thiết bị.", size=11.5, color=MUTED, align=PP_ALIGN.CENTER)
        _notes(slide, "Nêu rõ thông số nào thuộc UI và thông số nào thuộc thử nghiệm. Lượt đo đã báo cáo cố định max dimension 256, brush mask, seed 2026, radius 3 và CPU; radius không ảnh hưởng LaMa.")

        # 16. Metrics
        slide = _base_slide(prs, "Đánh giá", "Đọc PSNR, SSIM và thời gian sao cho đúng", 16)
        _card(slide, 0.68, 1.55, 5.82, 1.58, "PSNR (dB)", "Dựa trên MSE giữa ảnh khôi phục và ảnh sạch.\nCao hơn thường có nghĩa sai khác pixel nhỏ hơn.", accent=BLUE, body_size=13)
        _card(slide, 6.78, 1.55, 5.82, 1.58, "SSIM (0–1)", "So sánh cấu trúc, tương phản và độ sáng.\nGần 1 nghĩa là cấu trúc tương đồng hơn.", accent=GREEN, body_size=13)
        _card(slide, 0.68, 3.32, 5.82, 1.58, "Toàn ảnh và vùng mask", "Toàn ảnh tính cả pixel không bị hỏng.\nMasked metric chỉ chấm vùng thuật toán phải tái tạo.", accent=TEAL, body_size=13)
        _card(slide, 6.78, 3.32, 5.82, 1.58, "Thời gian", "Ghi thời gian mỗi phương pháp.\nLaMa gồm cả thời gian khởi chạy IOPaint từng case.", accent=ORANGE, body_size=13)
        _text(slide, 0.95, 5.55, 11.45, 0.72, "Chỉ tính PSNR / SSIM khi có ảnh reference sạch, cùng kích thước và căn chỉnh với ảnh đầu vào.", size=15, color=NAVY, bold=True, align=PP_ALIGN.CENTER)
        _notes(slide, "Giải thích vì sao báo cả full-image và mask-only metrics. PSNR/SSIM cần ảnh tham chiếu sạch; full-image có thể bị vùng nguyên vẹn làm điểm cao hơn, vì vậy masked metrics phù hợp hơn để xem phần khôi phục.")

        # 17. Real case
        slide = _base_slide(prs, "Ví dụ thực tế", "Một case benchmark: cùng ảnh khuyết, ba cách khôi phục", 17)
        panels = [
            ("Ảnh sạch / reference", "reference.png"),
            ("Input hỏng", "damaged.png"),
            ("Mask", "mask.png"),
            ("Telea", "Telea.png"),
            ("Navier–Stokes", "Navier-Stokes.png"),
            ("LaMa pretrained", "LaMa.png"),
        ]
        panel_w, panel_h = 3.87, 2.08
        for i, (label, filename) in enumerate(panels):
            row, col = divmod(i, 3)
            x, y = 0.62 + col * 4.08, 1.50 + row * 2.32
            _box(slide, x, y, panel_w, panel_h, fill=WHITE)
            _add_image_fit(slide, sample_case / filename, x + 0.12, y + 0.08, panel_w - 0.24, 1.62)
            _text(slide, x + 0.10, y + 1.73, panel_w - 0.20, 0.24, label, size=10.5, color=NAVY, bold=True, align=PP_ALIGN.CENTER)
        _text(
            slide,
            0.66,
            6.25,
            12.0,
            0.54,
            f"Ảnh: {sample_manifest['notes'].split('Author=')[1].split(';')[0]}, “{sample_manifest['notes'].split('Title=')[1].split(';')[0]}”, Flickr · CC BY 2.0 · {sample_manifest['source_url']}",
            size=8.6,
            color=MUTED,
            align=PP_ALIGN.CENTER,
        )
        _notes(slide, f"Đây là một ví dụ trực tiếp từ benchmark, không phải ảnh stock. Ảnh do {sample_manifest['notes'].split('Author=')[1].split(';')[0]} đăng, tiêu đề {sample_manifest['notes'].split('Title=')[1].split(';')[0]}, dùng theo CC BY 2.0 và trang nguồn được ghi ngay trên slide. So sánh trực quan cùng mask; điểm trung bình được xem ở slide tiếp theo.")

        # 18. Quality chart
        slide = _base_slide(prs, "Kết quả định lượng", "Chất lượng trong vùng mask trên 500 ảnh", 18)
        slide.shapes.add_picture(str(quality_chart), Inches(0.62), Inches(1.47), width=Inches(7.72))
        table_rows = [
            ["Phương pháp", "PSNR mask", "SSIM mask"],
            ["Telea", f"{summary['Telea']['mean_masked_psnr_db_finite']:.3f}", f"{summary['Telea']['mean_masked_ssim']:.3f}"],
            ["Navier–Stokes", f"{summary['Navier-Stokes']['mean_masked_psnr_db_finite']:.3f}", f"{summary['Navier-Stokes']['mean_masked_ssim']:.3f}"],
            ["LaMa", f"{summary['LaMa']['mean_masked_psnr_db_finite']:.3f}", f"{summary['LaMa']['mean_masked_ssim']:.3f}"],
        ]
        _add_table(slide, table_rows, 8.48, 2.03, 4.20, 2.36, [1.73, 1.25, 1.22], font_size=10)
        _card(slide, 8.55, 4.67, 4.05, 1.18, "Diễn giải", "LaMa cao nhất ở cả PSNR và SSIM vùng mask trong lượt benchmark này.", accent=GREEN, body_size=11.2)
        _text(slide, 0.90, 6.18, 11.6, 0.32, "500 ảnh · 1 mask brush / ảnh · reference sạch · cùng input cho mọi phương pháp", size=10.5, color=MUTED, align=PP_ALIGN.CENTER)
        _notes(slide, "Nêu các giá trị trung bình masked metrics. Trong tập cụ thể này, LaMa đạt 21,017 dB và 0,668; hai thuật toán OpenCV khoảng 19,3 dB và 0,59. Không diễn giải như kết luận phổ quát.")

        # 19. Runtime chart
        slide = _base_slide(prs, "Kết quả định lượng", "Đánh đổi chất lượng và tốc độ xử lý", 19)
        slide.shapes.add_picture(str(runtime_chart), Inches(0.62), Inches(1.52), width=Inches(7.58))
        telea_time = summary["Telea"]["mean_seconds"]
        ns_time = summary["Navier-Stokes"]["mean_seconds"]
        lama_time = summary["LaMa"]["mean_seconds"]
        ratio = lama_time / min(telea_time, ns_time)
        _card(slide, 8.45, 1.72, 4.05, 1.34, "Telea / Navier–Stokes", f"Khoảng {telea_time:.4f} / {ns_time:.4f} giây mỗi ảnh.\nPhù hợp khi cần tốc độ.", accent=BLUE, body_size=11.5)
        _card(slide, 8.45, 3.25, 4.05, 1.34, "LaMa pretrained", f"{lama_time:.2f} giây mỗi ảnh trên CPU.\nChậm hơn khoảng {ratio:,.0f} lần.", accent=GREEN, body_size=11.5)
        _text(slide, 8.56, 4.95, 3.85, 1.0, "Thời gian LaMa tính cả khởi chạy CLI IOPaint cho từng ảnh. GPU chưa được dùng trong lượt đo này.", size=11.5, color=MUTED, align=PP_ALIGN.CENTER)
        _notes(slide, "Trục thời gian là log để nhìn được cả hai thuật toán nhanh lẫn LaMa. Chênh lệch không chỉ do phép tính mạng mà còn bao gồm thời gian khởi chạy IOPaint cho mỗi case; máy chạy PyTorch CPU-only.")

        # 20. Fine-tuning data and stages
        slide = _base_slide(prs, "Fine-tuning LaMa", "Hai giai đoạn dữ liệu: Open Images rồi đến bộ ảnh tường em sưu tầm", 20)
        _flow(
            slide,
            [
                ("LaMa pretrained", "big-lama.pt\ncheckpoint gốc"),
                (
                    "Open Images",
                    f"{summary_2500['training_images'] + summary_2500['validation_images']:,} ảnh\n"
                    f"{summary_2500['training_images']:,} train / {summary_2500['validation_images']:,} val",
                ),
                (
                    "Ảnh tường em sưu tầm",
                    f"{wall_collection['images']} Openverse\n"
                    f"{summary_wall['training_images']} / {summary_wall['validation_images']} / "
                    f"{finetune_comparison['wall_test']['cases']}",
                ),
                ("Checkpoint chọn", "best validation PSNR\nepoch 3"),
            ],
            1.55,
            box_height=1.45,
            title_size=11.6,
            body_size=10,
            accent=GREEN,
        )
        _card(
            slide,
            0.72,
            3.34,
            5.78,
            2.14,
            "Giai đoạn 1 · 2.500 ảnh",
            f"Open Images train subset · {summary_2500['epochs']} epoch · {summary_2500['image_size']}×{summary_2500['image_size']}\n"
            f"Masked L1 · learning rate {summary_2500['learning_rate']:g}\n"
            f"Validation PSNR: {_vn(summary_2500['before']['masked_psnr_db'])} → {_vn(summary_2500['after']['masked_psnr_db'])} dB\n"
            f"Validation SSIM: {_vn(summary_2500['before']['masked_ssim'], 4)} → {_vn(summary_2500['after']['masked_ssim'], 4)}",
            accent=BLUE,
            body_size=11.2,
        )
        _card(
            slide,
            6.78,
            3.34,
            5.78,
            2.14,
            "Giai đoạn 2 · đóng góp dữ liệu của em",
            f"{wall_collection['images']} ảnh tường em sưu tầm từ Openverse; AI hỗ trợ tìm/lọc.\n"
            f"{wall_collection['licenses']['cc0']} CC0 · {wall_collection['licenses']['by']} CC BY · "
            f"{wall_collection['licenses']['by-sa']} CC BY-SA; có manifest nguồn/license.\n"
            f"{summary_wall['training_images']} train / {summary_wall['validation_images']} validation / "
            f"{finetune_comparison['wall_test']['cases']} test giữ riêng theo tác giả.",
            accent=TEAL,
            body_size=11.2,
        )
        _text(
            slide,
            0.9,
            5.82,
            11.5,
            0.55,
            "500 ảnh benchmark Open Images là tập đánh giá riêng; không dùng nhầm với hai tập fine-tune.",
            size=12,
            color=NAVY,
            bold=True,
            align=PP_ALIGN.CENTER,
        )
        _notes(
            slide,
            "Giải thích vai trò từng bộ. Giai đoạn nền fine-tune trên 2.500 ảnh Open Images, giữ 625 validation. Sau đó checkpoint này được fine-tune tiếp bằng bộ 150 ảnh tường em sưu tầm từ Openverse; em đóng góp bộ dữ liệu cho đề tài, tôi hỗ trợ tìm kiếm/sàng lọc. Chia 105/22/23 theo nhóm tác giả để test không lọt vào train hoặc chọn checkpoint. Bộ 500 ảnh là benchmark inference riêng.",
        )

        # 21. Fine-tuning preprocessing and flow
        slide = _base_slide(prs, "Tiền xử lý train LaMa", "Ảnh sạch trở thành mẫu huấn luyện như thế nào?", 21)
        _flow(
            slide,
            [
                ("Ảnh sạch", "Pillow → RGB tensor\n128×128"),
                ("Crop / augment", "random crop\nlật ngang 50%"),
                ("Mask tổng hợp", "brush / rectangle /\nmixed · 0/255"),
                ("LaMa forward", "ảnh + mask\n→ dự đoán"),
                ("Masked L1", "chỉ tính pixel\ntrong mask"),
            ],
            1.55,
            box_height=1.60,
            title_size=11.6,
            body_size=10.2,
            accent=GREEN,
        )
        _card(
            slide,
            0.78,
            3.75,
            5.72,
            1.72,
            "Cập nhật weights",
            "Adam · batch size 1 · learning rate 3e-6\nBackpropagation qua TorchScript LaMa generator.\n533 tensor tham số có thể cập nhật.",
            accent=BLUE,
            body_size=11.6,
        )
        _card(
            slide,
            6.78,
            3.75,
            5.72,
            1.72,
            "Validation và test tách riêng",
            "Mỗi epoch đo trên 22 ảnh validation với mask cố định; lưu checkpoint có masked PSNR cao nhất.\n23 ảnh test theo nhóm tác giả chỉ dùng sau khi chọn model.",
            accent=ORANGE,
            body_size=11.2,
        )
        _text(
            slide,
            0.9,
            5.85,
            11.5,
            0.48,
            "Ảnh gốc là target; vùng mask định rõ nơi tính loss, thay vì học từ ảnh hỏng không có ground truth.",
            size=12,
            color=MUTED,
            align=PP_ALIGN.CENTER,
        )
        _notes(
            slide,
            "Theo training/finetune_lama.py: mỗi ảnh train được cover-resize, crop ngẫu nhiên về 128×128 và có xác suất 50% lật ngang. Mask được sinh ngẫu nhiên theo kiểu brush, rectangle hoặc mixed, ở dạng nhị phân. TorchScript generator nhận ảnh và mask; masked L1 chỉ cộng sai số trên vùng mask. Adam cập nhật tham số. 22 ảnh validation dùng mask xác định để chọn checkpoint theo PSNR; 23 ảnh test được giữ hoàn toàn ngoài train/selection.",
        )

        # 22. Training validation results
        slide = _base_slide(prs, "Kết quả train", "Validation tăng sau fine-tune, nhưng mức tăng phụ thuộc từng giai đoạn", 22)
        slide.shapes.add_picture(
            str(validation_chart),
            Inches(0.55),
            Inches(1.62),
            width=Inches(6.52),
        )
        _card(
            slide,
            7.20,
            1.52,
            5.38,
            1.87,
            "Fine-tune 2.500 ảnh",
            f"PSNR mask: {_vn(summary_2500['before']['masked_psnr_db'])} → {_vn(summary_2500['after']['masked_psnr_db'])} dB\n"
            f"SSIM mask: {_vn(summary_2500['before']['masked_ssim'], 4)} → {_vn(summary_2500['after']['masked_ssim'], 4)}\n"
            f"{summary_2500['epochs']} epoch · {summary_2500['training_images']:,} train / "
            f"{summary_2500['validation_images']:,} validation",
            accent=BLUE,
            body_size=11.7,
        )
        _card(
            slide,
            7.20,
            3.62,
            5.38,
            1.98,
            "Fine-tune thêm ảnh tường",
            f"PSNR mask: {_vn(summary_wall['before']['masked_psnr_db'], 4)} → "
            f"{_vn(summary_wall['after']['masked_psnr_db'], 4)} dB\n"
            f"SSIM mask: {_vn(summary_wall['before']['masked_ssim'], 5)} → "
            f"{_vn(summary_wall['after']['masked_ssim'], 5)}\n"
            f"Best epoch {summary_wall['best_epoch']} · {summary_wall['changed_parameter_tensors']} tensor thay đổi",
            accent=GREEN,
            body_size=11.7,
        )
        _text(
            slide,
            0.85,
            6.12,
            11.6,
            0.45,
            "Hai validation set khác nhau: chỉ so sánh trước/sau trong cùng giai đoạn, không so sánh trực tiếp mức tuyệt đối.",
            size=11,
            color=MUTED,
            align=PP_ALIGN.CENTER,
        )
        _notes(
            slide,
            "Biểu đồ thể hiện chênh lệch before/after trên validation riêng của từng giai đoạn. Giai đoạn 2.500 ảnh cải thiện validation rõ hơn. Với 150 ảnh tường, PSNR chỉ tăng khoảng 0,032 dB và SSIM gần như không đổi; epoch 3 có validation PSNR cao nhất nên được chọn. Các tập validation khác nhau, không so sánh trực tiếp con số tuyệt đối giữa hai giai đoạn.",
        )

        # 23. Independent wall test
        slide = _base_slide(prs, "Test ảnh tường", "Checkpoint mới có cải thiện trên ảnh tường chưa từng thấy?", 23)
        slide.shapes.add_picture(
            str(wall_test_chart),
            Inches(0.55),
            Inches(1.58),
            width=Inches(7.36),
        )
        wall_rows = [
            ["Checkpoint", "PSNR mask", "SSIM mask"],
            [
                "LaMa pretrained",
                _vn(finetune_comparison["wall_test"]["models"]["pretrained"]["masked_psnr_db"], 4),
                _vn(finetune_comparison["wall_test"]["models"]["pretrained"]["masked_ssim"], 6),
            ],
            [
                "Fine-tune 2.500",
                _vn(finetune_comparison["wall_test"]["models"]["finetuned_2500"]["masked_psnr_db"], 4),
                _vn(finetune_comparison["wall_test"]["models"]["finetuned_2500"]["masked_ssim"], 6),
            ],
            [
                "+ 150 ảnh tường",
                _vn(finetune_comparison["wall_test"]["models"]["wall150_best"]["masked_psnr_db"], 4),
                _vn(finetune_comparison["wall_test"]["models"]["wall150_best"]["masked_ssim"], 6),
            ],
        ]
        _add_table(
            slide,
            wall_rows,
            8.00,
            1.83,
            4.65,
            2.55,
            [2.05, 1.35, 1.25],
            font_size=9.5,
        )
        _card(
            slide,
            8.00,
            4.63,
            4.65,
            1.36,
            "So với checkpoint 2.500 ảnh",
            f"PSNR {_vn(finetune_comparison['wall_test']['paired_deltas']['finetuned_2500_to_wall150_best']['masked_psnr_db']['mean_delta'], 4)} dB; "
            f"CI 95% [{_vn(finetune_comparison['wall_test']['paired_deltas']['finetuned_2500_to_wall150_best']['masked_psnr_db']['ci95_t'][0], 4)}; "
            f"{_vn(finetune_comparison['wall_test']['paired_deltas']['finetuned_2500_to_wall150_best']['masked_psnr_db']['ci95_t'][1], 4)}].\n"
            f"Δ SSIM {_vn(finetune_comparison['wall_test']['paired_deltas']['finetuned_2500_to_wall150_best']['masked_ssim']['mean_delta'], 6)} "
            f"(95% CI [{_vn(finetune_comparison['wall_test']['paired_deltas']['finetuned_2500_to_wall150_best']['masked_ssim']['ci95_t'][0], 6)}; "
            f"{_vn(finetune_comparison['wall_test']['paired_deltas']['finetuned_2500_to_wall150_best']['masked_ssim']['ci95_t'][1], 6)}]).",
            accent=ORANGE,
            body_size=10.5,
        )
        _text(
            slide,
            0.78,
            6.20,
            11.8,
            0.42,
            "23 ảnh test tách theo tác giả/source, không tham gia train hay chọn best epoch → chưa chứng minh được cải thiện đáng tin cậy.",
            size=11,
            color=NAVY,
            bold=True,
            align=PP_ALIGN.CENTER,
        )
        _notes(
            slide,
            "Đây là phép thử quan trọng nhất cho câu hỏi dữ liệu tường có cải thiện không. Checkpoint mới tăng PSNR trung bình 0,0302 dB so với checkpoint 2.500 ảnh; khoảng tin cậy t 95% từ −0,0010 đến +0,0615 và SSIM gần như không đổi. Vì khoảng tin cậy chứa 0 trên 23 ảnh, không kết luận có cải thiện đáng tin cậy. Đây không phủ nhận đóng góp dataset; nó mô tả kết quả của lần train này.",
        )

        # 24. General held-out test
        slide = _base_slide(prs, "Test tổng quát", "Kiểm tra khả năng giữ chất lượng trên 100 ảnh Open Images", 24)
        slide.shapes.add_picture(
            str(general_test_chart),
            Inches(0.52),
            Inches(1.57),
            width=Inches(7.52),
        )
        general_rows = [
            ["Checkpoint", "PSNR", "SSIM"],
            [
                "Pretrained",
                _vn(finetune_comparison["general_test"]["models"]["pretrained"]["masked_psnr_db"], 4),
                _vn(finetune_comparison["general_test"]["models"]["pretrained"]["masked_ssim"], 6),
            ],
            [
                "Fine-tune 2.500",
                _vn(finetune_comparison["general_test"]["models"]["finetuned_2500"]["masked_psnr_db"], 4),
                _vn(finetune_comparison["general_test"]["models"]["finetuned_2500"]["masked_ssim"], 6),
            ],
            [
                "Wall · 1 epoch",
                _vn(finetune_comparison["general_test"]["models"]["wall150_previous_final"]["masked_psnr_db"], 4),
                _vn(finetune_comparison["general_test"]["models"]["wall150_previous_final"]["masked_ssim"], 6),
            ],
            [
                "Wall · best",
                _vn(finetune_comparison["general_test"]["models"]["wall150_best"]["masked_psnr_db"], 4),
                _vn(finetune_comparison["general_test"]["models"]["wall150_best"]["masked_ssim"], 6),
            ],
        ]
        _add_table(
            slide,
            general_rows,
            8.10,
            1.68,
            4.53,
            2.75,
            [2.05, 1.20, 1.28],
            font_size=9,
        )
        _card(
            slide,
            8.10,
            4.68,
            4.53,
            1.37,
            "Best wall model so với 2.500 ảnh",
            f"PSNR {_vn(finetune_comparison['general_test']['paired_deltas']['finetuned_2500_to_wall150_best']['masked_psnr_db']['mean_delta'], 4)} dB; "
            f"CI 95% [{_vn(finetune_comparison['general_test']['paired_deltas']['finetuned_2500_to_wall150_best']['masked_psnr_db']['ci95_t'][0], 4)}; "
            f"{_vn(finetune_comparison['general_test']['paired_deltas']['finetuned_2500_to_wall150_best']['masked_psnr_db']['ci95_t'][1], 4)}].\n"
            f"Δ SSIM {_vn(finetune_comparison['general_test']['paired_deltas']['finetuned_2500_to_wall150_best']['masked_ssim']['mean_delta'], 6)} "
            f"(95% CI [{_vn(finetune_comparison['general_test']['paired_deltas']['finetuned_2500_to_wall150_best']['masked_ssim']['ci95_t'][0], 6)}; "
            f"{_vn(finetune_comparison['general_test']['paired_deltas']['finetuned_2500_to_wall150_best']['masked_ssim']['ci95_t'][1], 6)}]).",
            accent=TEAL,
            body_size=10.3,
        )
        _text(
            slide,
            0.78,
            6.23,
            11.8,
            0.38,
            "Cùng 100 ảnh / mask / seed; best wall checkpoint không vượt checkpoint wall 1 epoch trước một cách chắc chắn.",
            size=10.8,
            color=MUTED,
            align=PP_ALIGN.CENTER,
        )
        _notes(
            slide,
            "Dùng đúng cùng 100 ảnh, mask và seed của phép so sánh trước. Fine-tune 2.500 ảnh cải thiện rõ so với pretrained. Best checkpoint wall mới hơn checkpoint 2.500 ảnh khoảng 0,044 dB PSNR, nhưng thay đổi SSIM nhỏ và CI chứa 0. So với bản wall 1 epoch trước đó, PSNR trung bình của bản mới thấp hơn 0,019 dB, nhưng CI cũng chứa 0; không khẳng định model mới tốt hơn bản cũ.",
        )

        # 25. Contributions
        slide = _base_slide(
            prs,
            "Đóng góp cá nhân",
            "Các phần em đóng góp: dữ liệu, tích hợp thuật toán và thực nghiệm",
            25,
        )
        contribution_cards = [
            (
                "Bộ ảnh tường",
                "Sưu tầm và đóng góp 150 ảnh Openverse; lập danh sách nguồn / license. AI hỗ trợ tìm và sàng lọc.",
                BLUE,
            ),
            (
                "Kết hợp thuật toán",
                "Tích hợp OpenCV Telea, Navier–Stokes và LaMa qua IOPaint; đưa vào cùng luồng nhận ảnh + mask để so sánh.",
                TEAL,
            ),
            (
                "Ứng dụng tương tác",
                "Xây dựng luồng upload, vẽ mask, chọn phương pháp, xem / tải kết quả; nhận ảnh tham chiếu để chấm điểm.",
                ORANGE,
            ),
            (
                "Tiền xử lý",
                "Đọc ảnh, chuẩn hóa màu và kích thước mask; chuyển mask về nhị phân, giữ nguyên pixel ngoài vùng cần lấp.",
                GREEN,
            ),
            (
                "Fine-tune có kiểm soát",
                "Tiếp tục từ checkpoint 2.500 ảnh; dùng masked L1, chia train / validation / test và chọn best epoch.",
                BLUE,
            ),
            (
                "Benchmark và kiểm thử",
                "Chạy 500 ảnh để so sánh thuật toán; đánh giá LaMa trên 23 ảnh tường và 100 ảnh tổng quát bằng PSNR / SSIM.",
                TEAL,
            ),
        ]
        card_width = 3.88
        card_height = 1.68
        x_positions = [0.66, 4.73, 8.80]
        y_positions = [1.50, 3.44]
        for index, (title, body, accent) in enumerate(contribution_cards):
            row, column = divmod(index, 3)
            _card(
                slide,
                x_positions[column],
                y_positions[row],
                card_width,
                card_height,
                title,
                body,
                accent=accent,
                title_size=14,
                body_size=10.4,
            )
        _text(
            slide,
            0.90,
            5.65,
            11.5,
            0.65,
            "Đóng góp là xây dựng hệ thống và tổ chức đánh giá; các thuật toán gốc thuộc về tác giả / thư viện tương ứng.",
            size=12,
            color=NAVY,
            bold=True,
            align=PP_ALIGN.CENTER,
        )
        _notes(
            slide,
            "Trình bày các đóng góp cụ thể: em sưu tầm và đóng góp 150 ảnh tường có manifest; kết hợp Telea, Navier–Stokes và LaMa vào cùng ứng dụng để dùng chung ảnh/mask; xây dựng giao diện, tiền xử lý mask/ảnh, fine-tune LaMa từ checkpoint 2.500 ảnh; tổ chức benchmark và đánh giá bằng PSNR/SSIM. AI hỗ trợ tìm kiếm/sàng lọc ảnh. Nhấn mạnh phần đóng góp là dữ liệu, tích hợp, pipeline và kiểm chứng; không nhận tác giả các thuật toán gốc. Chỉ giữ những nội dung đúng với phần em thực sự đảm nhiệm trong nhóm.",
        )

        # 26. Limitations and conclusion
        slide = _base_slide(prs, "Giới hạn và kết luận", "Đóng góp dữ liệu đã thực hiện; mức cải thiện cần kết luận trung thực", 26)
        _card(
            slide,
            0.68,
            1.50,
            5.82,
            3.28,
            "Giới hạn",
            "• 150 ảnh tường; test độc lập chỉ 23 ảnh.\n• Ảnh sưu tầm trực tuyến; ghi nguồn / license theo từng ảnh.\n• Fine-tune dùng TorchScript generator + masked L1; không phải full recipe LaMa.\n• Benchmark tổng quát dùng 500 ảnh, một brush mask / ảnh, max cạnh 256 px.\n• Chạy CPU; LaMa chậm hơn OpenCV đáng kể.",
            accent=ORANGE,
            body_size=11.5,
        )
        _card(
            slide,
            6.78,
            1.50,
            5.82,
            3.28,
            "Kết luận và hướng tiếp",
            "• Đã bổ sung bộ ảnh em sưu tầm vào pipeline fine-tune.\n• Wall test: +0,030 dB PSNR nhưng CI chứa 0; chưa chứng minh cải thiện.\n• Giữ bộ test tách biệt; mở rộng thêm ảnh tường / dạng mask.\n• Báo cáo nguồn, license, mean và khoảng tin cậy.",
            accent=BLUE,
            body_size=11.7,
        )
        _box(slide, 0.92, 5.17, 11.45, 0.92, fill=NAVY, line=NAVY)
        _text(
            slide,
            1.14,
            5.34,
            11.0,
            0.53,
            "KẾT LUẬN: em đã đóng góp bộ ảnh sưu tầm; lần fine-tune này cho tín hiệu tăng rất nhỏ, chưa đủ kết luận cải thiện rõ.",
            size=14,
            color=WHITE,
            bold=True,
            align=PP_ALIGN.CENTER,
        )
        _text(slide, 1.0, 6.34, 11.2, 0.35, "Em xin cảm ơn thầy/cô và các bạn đã lắng nghe.", size=13, color=MUTED, align=PP_ALIGN.CENTER)
        _notes(
            slide,
            "Kết luận cần tách hai điều: đóng góp dữ liệu của em là có thật và đã được đưa vào fine-tuning; còn hiệu quả tăng chất lượng chưa được chứng minh chắc chắn trên test tường nhỏ. Nêu hạn chế 23 ảnh test, dữ liệu nguồn mở, loss masked L1 đơn giản và CPU. Nếu được hỏi cải thiện không, trả lời PSNR tăng trung bình 0,030 dB nhưng khoảng tin cậy chứa 0, nên chưa kết luận chắc chắn.",
        )

        prs.save(OUTPUT)
    return OUTPUT


if __name__ == "__main__":
    print(build_presentation())
