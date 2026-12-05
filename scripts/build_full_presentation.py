"""Build the full Vietnamese project presentation for the inpainting system."""

from __future__ import annotations

import csv
import json
import tempfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches

try:
    from . import build_2500_benchmark_presentation as shared
except ImportError:
    import build_2500_benchmark_presentation as shared

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "dataset"
RESULTS = ROOT / "results"
BENCHMARK = RESULTS / "open_images_validation_2500_comparison"
TRAIN_SUMMARY = RESULTS / "lama_finetune_2500" / "summary.json"
WALL_SUMMARY = RESULTS / "lama_finetune_wall150_best" / "summary.json"
WALL_COMPARISON = RESULTS / "lama_finetune_wall150_best" / "comparison.json"
WALL_REPORT = DATASET / "wall_photos_openverse_150" / "collection_report.json"
OUTPUT = ROOT / "Thuyet_trinh_Image_Inpainting_day_du.pptx"

NAVY = shared.NAVY
TEAL = shared.TEAL
BLUE = shared.BLUE
ORANGE = shared.ORANGE
GREEN = shared.GREEN
MUTED = shared.MUTED
WHITE = shared.WHITE
METHODS = shared.METHODS
METHOD_LABELS = shared.METHOD_LABELS


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def _read_json(path: Path) -> dict:
    with path.open(encoding="utf-8") as stream:
        return json.load(stream)


def _notes(slide, text: str) -> None:
    slide.notes_slide.notes_text_frame.text = text


def _flow(
    slide,
    items: tuple[tuple[str, str], ...],
    y: float,
    *,
    x: float = 0.68,
    total_width: float = 11.98,
    height: float = 1.65,
    body_size: float = 10.5,
) -> None:
    gap = 0.28
    width = (total_width - gap * (len(items) - 1)) / len(items)
    for index, (title, body) in enumerate(items):
        left = x + index * (width + gap)
        shared._card(
            slide,
            left,
            y,
            width,
            height,
            f"{index + 1} · {title}",
            body,
            accent=(BLUE, TEAL, ORANGE, GREEN, NAVY)[index % 5],
            body_size=body_size,
        )
        if index < len(items) - 1:
            shared._text(
                slide,
                left + width,
                y + height / 2 - 0.2,
                gap,
                0.4,
                "→",
                size=18,
                color=TEAL,
                bold=True,
                align=PP_ALIGN.CENTER,
            )


def _add_image_fit(slide, path: Path, x: float, y: float, width: float, height: float) -> None:
    with Image.open(path) as image:
        image_width, image_height = image.size
    scale = min(width / image_width, height / image_height)
    rendered_width = width * scale
    rendered_height = height * scale
    slide.shapes.add_picture(
        str(path),
        Inches(x + (width - rendered_width) / 2),
        Inches(y + (height - rendered_height) / 2),
        width=Inches(rendered_width),
        height=Inches(rendered_height),
    )


def _format(value: float, digits: int = 3) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def _sample_credit(manifest: list[dict[str, str]], filename: str) -> str:
    record = next(row for row in manifest if row["filename"] == filename)
    notes = record.get("notes", "")
    author = next(
        (part.removeprefix("Author=") for part in notes.split("; ") if part.startswith("Author=")),
        "tác giả ghi trong manifest",
    )
    title = next(
        (part.removeprefix("Title=") for part in notes.split("; ") if part.startswith("Title=")),
        "ảnh benchmark",
    )
    return (
        f"Ảnh minh họa: {author}, “{title}” · CC BY 2.0 · "
        f"{record['source_url']}"
    )


def build_presentation() -> Path:
    summary_rows = _read_csv(BENCHMARK / "summary.csv")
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
        raise ValueError(f"Tập phương pháp kết quả không hợp lệ: {sorted(summary)}")

    paired = _read_json(BENCHMARK / "paired_deltas.json")
    wall_report = _read_json(WALL_REPORT)
    train_summary = _read_json(TRAIN_SUMMARY)
    wall_summary = _read_json(WALL_SUMMARY)
    wall_comparison = _read_json(WALL_COMPARISON)
    wall_test = wall_comparison["wall_test"]
    wall_test_delta = wall_test["paired_deltas"]["finetuned_2500_to_wall150_best"]
    results = _read_csv(BENCHMARK / "results.csv")
    manifest = _read_csv(DATASET / "open_images_validation_2500" / "manifest.csv")
    sample_dir = sorted((BENCHMARK / "sample_cases").iterdir())[0]
    sample_filename = next(
        row["filename"] for row in results if row["method"] == "Telea"
    )
    sample_credit = _sample_credit(manifest, sample_filename)

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    with tempfile.TemporaryDirectory(prefix="inpainting-full-slides-") as temp_name:
        chart_dir = Path(temp_name)
        quality_chart = shared._quality_chart(summary, chart_dir / "quality.png")
        runtime_chart = shared._runtime_chart(summary, chart_dir / "runtime.png")
        training_chart = shared._training_chart(
            train_summary,
            wall_summary,
            chart_dir / "training.png",
        )

        # 1. Cover
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = NAVY
        shared._text(
            slide,
            0.8,
            1.0,
            11.8,
            1.45,
            "KHÔI PHỤC ẢNH\nIMAGE INPAINTING",
            size=32,
            color=WHITE,
            bold=True,
            align=PP_ALIGN.CENTER,
        )
        shared._text(
            slide,
            1.1,
            3.1,
            11.1,
            1.05,
            "Nguồn dữ liệu · tiền xử lý · thuật toán · kết quả · đóng góp cá nhân",
            size=18,
            color=RGBColor(180, 226, 218),
            align=PP_ALIGN.CENTER,
        )
        shared._text(
            slide,
            1.1,
            5.45,
            11.1,
            0.65,
            "Vũ Văn Nam · 20230254",
            size=13,
            color=WHITE,
            align=PP_ALIGN.CENTER,
        )
        _notes(
            slide,
            "Em giới thiệu đề tài khôi phục vùng ảnh bị mất hoặc che khuất. "
            "Bài trình bày đi theo đúng luồng: dữ liệu lấy từ đâu, ảnh được xử lý thế nào, "
            "thuật toán chạy ra sao, kết quả có cải thiện không và em đã đóng góp những gì.",
        )

        # 2. Purpose and overview
        slide = shared._slide(prs, "1 · Đề tài giải quyết vấn đề gì?", 2)
        shared._card(
            slide,
            0.72,
            1.48,
            5.78,
            2.0,
            "Bài toán",
            "Cho ảnh có vùng bị xóa/che và một mask chỉ vùng đó. Thuật toán ước lượng nội dung còn thiếu, rồi trả ảnh đã khôi phục.",
            accent=BLUE,
            body_size=13,
        )
        shared._card(
            slide,
            6.78,
            1.48,
            5.78,
            2.0,
            "Mục tiêu thực nghiệm",
            "So sánh Telea, Navier–Stokes và các checkpoint LaMa trên cùng 2.500 ảnh, mask và ảnh tham chiếu.",
            accent=GREEN,
            body_size=13,
        )
        _flow(
            slide,
            (
                ("Dữ liệu", "2.500 ảnh benchmark\n+ 150 ảnh tường"),
                ("Ứng dụng", "Streamlit\nvẽ mask / chọn cách chạy"),
                ("Đánh giá", "PSNR / SSIM\n+ thời gian inference"),
            ),
            4.05,
            height=1.55,
            body_size=12,
        )
        shared._text(
            slide,
            0.9,
            6.03,
            11.5,
            0.55,
            "Kết quả chính: LaMa fine-tuned đạt chất lượng cao hơn; Telea và Navier–Stokes chạy nhanh hơn nhiều.",
            size=13,
            color=NAVY,
            bold=True,
            align=PP_ALIGN.CENTER,
        )
        _notes(
            slide,
            "Inpainting không phục hồi được đúng pixel ban đầu nếu không có ảnh gốc; mô hình tạo ra một ước lượng hợp lý. "
            "Trong đề tài, ảnh tham chiếu sạch được giữ lại để chấm điểm, còn người dùng ứng dụng có thể chỉ đưa ảnh cần sửa.",
        )

        # 3. Dataset roles
        slide = shared._slide(prs, "2 · Ba bộ dữ liệu, ba vai trò khác nhau", 3)
        cards = (
            (
                "Open Images train · 2.500 ảnh",
                "Dữ liệu nền để fine-tune LaMa.\n"
                f"Chia {train_summary['training_images']:,} train / "
                f"{train_summary['validation_images']:,} validation.",
                BLUE,
            ),
            (
                "Open Images validation · 2.500 ảnh",
                "Tập benchmark độc lập để so sánh 5 điều kiện.\n"
                "Không dùng để train hoặc chọn checkpoint.",
                TEAL,
            ),
            (
                "Openverse · 150 ảnh tường",
                "Bộ ảnh em tự tìm và sàng lọc để fine-tune bổ sung.\n"
                "Chia train / validation / test theo nguồn/tác giả.",
                ORANGE,
            ),
        )
        for index, (title, body, color) in enumerate(cards):
            shared._card(
                slide,
                0.68 + index * 4.08,
                1.6,
                3.84,
                3.15,
                title,
                body,
                accent=color,
                body_size=12.4,
            )
        shared._text(
            slide,
            0.86,
            5.22,
            11.65,
            0.9,
            "Train dùng để cập nhật trọng số · Validation dùng để chọn checkpoint · Test dùng một lần ở cuối để đánh giá.",
            size=15,
            color=NAVY,
            bold=True,
            align=PP_ALIGN.CENTER,
        )
        _notes(
            slide,
            "Không gộp ba bộ này thành một. Tập train Open Images dùng cho học; tập validation Open Images mới "
            "được giữ lại để đánh giá độc lập cả ba thuật toán; 150 ảnh tường là phần dữ liệu em sưu tầm để thử fine-tune theo miền tường.",
        )

        # 4. Sources and licenses
        slide = shared._slide(prs, "3 · Bộ dữ liệu lấy từ đâu?", 4)
        shared._card(
            slide,
            0.72,
            1.48,
            5.78,
            2.16,
            "Open Images",
            "Ảnh validation tải từ kho Open Images.\n"
            "Chọn metadata CC BY 2.0; manifest giữ ImageID, tác giả, tiêu đề và URL nguồn.\n"
            "Seed chọn mẫu: 2026.",
            accent=BLUE,
            body_size=11.8,
        )
        shared._card(
            slide,
            6.78,
            1.48,
            5.78,
            2.16,
            "Bộ ảnh tường do em sưu tầm",
            f"{wall_report['downloaded']} ảnh Openverse · "
            f"{wall_report['unique_creators']} tác giả khác nhau.\n"
            f"Giấy phép: {wall_report['licenses']['by']} CC BY, "
            f"{wall_report['licenses']['cc0']} CC0, "
            f"{wall_report['licenses']['by-sa']} CC BY-SA.\n"
            "Không phải ảnh em tự chụp; từng ảnh có URL và license trong manifest.",
            accent=ORANGE,
            body_size=11.8,
        )
        shared._card(
            slide,
            0.72,
            3.98,
            11.84,
            1.42,
            "Ghi công và tái sử dụng",
            "Khi đưa ảnh vào báo cáo hoặc chia sẻ lại, giữ thông tin tác giả/nguồn và làm theo điều kiện license của từng ảnh.",
            accent=GREEN,
            body_size=13,
        )
        shared._text(
            slide,
            0.85,
            5.75,
            11.55,
            0.62,
            "Open Images metadata: storage.googleapis.com/openimages/2018_04 · "
            "Openverse: openverse.org · provenance nằm trong manifest.csv.",
            size=10.5,
            color=MUTED,
            align=PP_ALIGN.CENTER,
        )
        _notes(
            slide,
            "Nguồn không chỉ là tên website. Open Images lưu thông tin attribution theo từng ImageID; "
            "bộ tường được tìm qua Openverse và được lưu nguồn/license trong manifest. "
            "Cần nói rõ đây là bộ ảnh do em sưu tầm, không phải ảnh tự chụp.",
        )

        # 5. Split explanation
        slide = shared._slide(prs, "4 · Vì sao 150 ảnh lại chia train / validation / test?", 5)
        _flow(
            slide,
            (
                ("105 · Train", "Mô hình xem ảnh/mask\nvà cập nhật trọng số"),
                ("22 · Validation", "Theo dõi từng epoch\nchọn checkpoint tốt"),
                ("23 · Test", "Giữ kín đến cuối\nđánh giá độc lập"),
            ),
            1.63,
            height=1.78,
            body_size=11.5,
        )
        shared._card(
            slide,
            0.78,
            3.88,
            5.72,
            1.63,
            "Chia theo tác giả / nguồn",
            "Ảnh cùng người đăng hoặc cùng nguồn không bị rải sang train và test; giảm nguy cơ ảnh gần giống nhau làm kết quả đẹp giả.",
            accent=BLUE,
            body_size=11.5,
        )
        shared._card(
            slide,
            6.78,
            3.88,
            5.72,
            1.63,
            "Không train cả 150 trong phép thử",
            "Nếu test cũng đi vào train thì không còn phép đo độc lập. Sau khi chốt báo cáo, có thể train bản triển khai bằng cả 150, nhưng cần bộ test mới.",
            accent=ORANGE,
            body_size=11.5,
        )
        shared._text(
            slide,
            0.9,
            5.82,
            11.5,
            0.48,
            "Test chỉ có 23 ảnh nên khoảng tin cậy rộng; đây là hạn chế cần nêu, không nên che đi.",
            size=12,
            color=NAVY,
            bold=True,
            align=PP_ALIGN.CENTER,
        )
        _notes(
            slide,
            "Train là nơi model được cập nhật, validation là nơi chọn epoch, còn test phải chưa từng tham gia hai việc đó. "
            "Nếu train toàn bộ 150 ảnh thì có thể có model cuối dùng nhiều dữ liệu hơn, nhưng không thể dùng lại chính 150 ảnh "
            "để chứng minh model tổng quát hóa tốt.",
        )

        # 6. System architecture
        slide = shared._slide(prs, "5 · Luồng hoạt động của chương trình", 6)
        _flow(
            slide,
            (
                ("Tải ảnh", "Streamlit nhận JPG/PNG\nvà đọc ảnh"),
                ("Tạo mask", "Vẽ tự do / chữ nhật\nxác định vùng hỏng"),
                ("Chọn thuật toán", "Telea · Navier–Stokes\nhoặc LaMa"),
                ("Khôi phục", "Chạy đúng thuật toán\nvới cùng ảnh + mask"),
                ("Xem / tải", "Hiển thị kết quả\nPNG / CSV / metric"),
            ),
            1.78,
            height=1.82,
            body_size=10.5,
        )
        shared._card(
            slide,
            0.78,
            4.18,
            5.72,
            1.42,
            "Ảnh không bị ghi đè",
            "Kết quả là ảnh mới. Pixel ngoài mask được giữ nguyên từ ảnh đầu vào.",
            accent=GREEN,
            body_size=12,
        )
        shared._card(
            slide,
            6.78,
            4.18,
            5.72,
            1.42,
            "Ảnh tham chiếu là tùy chọn",
            "Có reference cùng kích thước/căn chỉnh thì mới tính PSNR/SSIM; thiếu reference vẫn chạy inpainting.",
            accent=TEAL,
            body_size=12,
        )
        _notes(
            slide,
            "Đây là kiến trúc người dùng nhìn thấy. App điều phối ảnh và mask đến Telea, Navier–Stokes hoặc LaMa, "
            "sau đó hiển thị và cho tải kết quả. Reference không bắt buộc cho ứng dụng, nhưng bắt buộc để chấm chất lượng.",
        )

        # 7. UI steps
        slide = shared._slide(prs, "6 · Giao diện Streamlit: người dùng thao tác ra sao?", 7)
        shared._card(
            slide,
            0.72,
            1.46,
            5.78,
            1.65,
            "Bước 1–2 · Ảnh và mask",
            "Tải JPG/JPEG/PNG → xem kích thước/định dạng → vẽ tự do hoặc chữ nhật trên canvas. "
            "Có thể xóa mask để vẽ lại.",
            accent=BLUE,
            body_size=12,
        )
        shared._card(
            slide,
            6.78,
            1.46,
            5.78,
            1.65,
            "Bước 3–4 · Chạy thuật toán",
            "Chọn Telea, Navier–Stokes hoặc LaMa. Radius dùng cho hai thuật toán OpenCV; thiết bị LaMa chọn auto/CPU/CUDA.",
            accent=GREEN,
            body_size=12,
        )
        shared._card(
            slide,
            0.72,
            3.42,
            5.78,
            1.65,
            "Bước 5 · Đánh giá / so sánh",
            "Nếu tải ảnh gốc tham chiếu cùng kích thước, app hiển thị PSNR/SSIM toàn ảnh và trong mask. "
            "Có thể chạy bảng so sánh ba phương pháp.",
            accent=ORANGE,
            body_size=12,
        )
        shared._card(
            slide,
            6.78,
            3.42,
            5.78,
            1.65,
            "Bước 6 · Lưu kết quả",
            "Xem ảnh phục hồi, thời gian chạy và tải PNG. Bảng so sánh có thể tải thành CSV.",
            accent=TEAL,
            body_size=12,
        )
        shared._text(
            slide,
            0.84,
            5.58,
            11.7,
            0.55,
            "Đóng góp phần mềm: giao diện tương tác để thử cùng thuật toán trên ảnh người dùng, không chỉ chạy script benchmark.",
            size=12,
            color=NAVY,
            bold=True,
            align=PP_ALIGN.CENTER,
        )
        _notes(
            slide,
            "Khi thuyết trình, có thể mô tả một lần chạy: tải ảnh, tô vùng hỏng, chọn thuật toán, bấm khôi phục, "
            "xem và tải ảnh. Nếu muốn đo chất lượng thì cần tải thêm ảnh gốc tương ứng; app tự kiểm tra kích thước.",
        )

        # 8. App image and mask preprocessing
        slide = shared._slide(prs, "7 · Tiền xử lý trong ứng dụng: từ file đến mask đúng kích thước", 8)
        _flow(
            slide,
            (
                ("Đọc file", "Pillow giải mã\nảnh thành uint8"),
                ("Chuẩn hóa màu", "RGB → BGR cho\nOpenCV"),
                ("Canvas xem trước", "Chỉ co preview\n≤ 760 × 560"),
                ("Lấy nét vẽ", "Alpha / khác nền\n→ vùng được tô"),
                ("Mask cuối", "Resize nearest-neighbor\n0 / 255, đúng ảnh gốc"),
            ),
            1.57,
            height=1.86,
            body_size=10.2,
        )
        shared._card(
            slide,
            0.78,
            3.92,
            5.72,
            1.55,
            "Ý nghĩa mask",
            "Trắng 255 = thuật toán được phép sửa. Đen 0 = pixel phải giữ nguyên. Mask phải có cùng chiều cao/rộng với ảnh.",
            accent=TEAL,
            body_size=12,
        )
        shared._card(
            slide,
            6.78,
            3.92,
            5.72,
            1.55,
            "Không làm giảm độ phân giải ảnh gốc",
            "App giữ ảnh đầu vào ở kích thước ban đầu; chỉ canvas hiển thị được thu nhỏ. Nét vẽ được quy đổi ngược về ảnh gốc.",
            accent=GREEN,
            body_size=12,
        )
        _notes(
            slide,
            "Chỗ dễ nhầm là ảnh trên canvas được co để vừa màn hình, nhưng app không thay đổi ảnh dùng để xử lý. "
            "Từ dữ liệu canvas, alpha hoặc độ khác nền tạo mask, rồi nearest-neighbor đưa mask về đúng kích thước ảnh gốc "
            "để không sinh pixel xám ở biên.",
        )

        # 9. Benchmark preprocessing
        slide = shared._slide(prs, "8 · Tiền xử lý benchmark: mỗi ảnh đi qua các bước nào?", 9)
        _flow(
            slide,
            (
                ("Reference sạch", "Sửa hướng EXIF\nchuyển RGB"),
                ("Chuẩn hóa", "Giữ tỉ lệ rồi\ncenter-crop 256²"),
                ("Sinh mask", "4 nét brush\nseed 2026"),
                ("Tạo input", "Cổ điển: vùng mask đen\nLaMa: ảnh + mask"),
                ("Đo", "Giữ ngoài mask\nPSNR / SSIM"),
            ),
            1.53,
            height=1.85,
            body_size=10.2,
        )
        shared._card(
            slide,
            0.78,
            3.92,
            5.72,
            1.5,
            "Mask giống nhau cho mọi phương pháp",
            f"Trung bình chiếm {10.55:.2f}% ảnh; khoảng quan sát "
            f"{3.21:.2f}%–{19.10:.2f}%. Mỗi ảnh có đúng một mask tái lập được.",
            accent=BLUE,
            body_size=11.8,
        )
        shared._card(
            slide,
            6.78,
            3.92,
            5.72,
            1.5,
            "Vì sao tách benchmark khỏi train?",
            "2.500 ảnh validation chỉ làm reference/đánh giá; train IDs không giao với benchmark IDs.",
            accent=ORANGE,
            body_size=11.8,
        )
        _notes(
            slide,
            "Benchmark khác luồng ứng dụng: ảnh được căn về 256×256 để tất cả phương pháp nhận cùng kích thước. "
            "Mask brush được tạo bằng seed cố định. Telea/NS nhận ảnh khuyết và mask; TorchScript LaMa nhận ảnh tham chiếu "
            "cùng mask rồi tự xử lý vùng khuyết theo giao diện model.",
        )

        # 10. Algorithm details
        slide = shared._slide(prs, "9 · Ba thuật toán được kết hợp trong ứng dụng", 10)
        algorithm_cards = (
            (
                "Telea · OpenCV",
                "Fast Marching mở rộng từ biên đã biết vào vùng mask.\n"
                "Nhanh; hợp vùng khuyết nhỏ, nội suy cục bộ.\n"
                "Không có weights để train.",
                BLUE,
            ),
            (
                "Navier–Stokes · OpenCV",
                "PDE lan truyền hướng gradient/đường đồng mức vào vùng mất.\n"
                "Có thể nối nét mảnh; yếu với texture/đối tượng phức tạp.\n"
                "Không có weights để train.",
                ORANGE,
            ),
            (
                "LaMa · học sâu",
                "Mạng pretrained dùng Fourier convolutions để khai thác ngữ cảnh rộng.\n"
                "Có thể fine-tune checkpoint bằng ảnh/mask và loss.\n"
                "Chạy chậm hơn trên CPU.",
                GREEN,
            ),
        )
        for index, (title, body, color) in enumerate(algorithm_cards):
            shared._card(
                slide,
                0.68 + index * 4.08,
                1.55,
                3.84,
                3.6,
                title,
                body,
                accent=color,
                body_size=12,
            )
        shared._text(
            slide,
            0.86,
            5.62,
            11.65,
            0.6,
            "So sánh có 5 điều kiện: 2 baseline cổ điển + LaMa pretrained + LaMa fine-tune 2.500 + LaMa fine-tune thêm 150 ảnh.",
            size=12.5,
            color=NAVY,
            bold=True,
            align=PP_ALIGN.CENTER,
        )
        _notes(
            slide,
            "Telea và Navier–Stokes là hai baseline không học. LaMa khác ở chỗ có checkpoint học được và có thể cập nhật trọng số. "
            "Năm điều kiện benchmark không phải năm thuật toán độc lập: đó là ba họ thuật toán, trong đó LaMa có ba trạng thái.",
        )

        # 11. LaMa training pipeline
        slide = shared._slide(prs, "10 · LaMa được fine-tune như thế nào?", 11)
        _flow(
            slide,
            (
                ("Ảnh sạch", "EXIF → RGB\ncrop 128 × 128"),
                ("Augmentation", "Random crop\nlật ngang 50%"),
                ("Mask tổng hợp", "Brush / rectangle /\nmixed"),
                ("Forward", "Ảnh + mask\n→ dự đoán"),
                ("Cập nhật", "Masked L1\n+ Adam"),
            ),
            1.55,
            height=1.8,
            body_size=10.2,
        )
        shared._card(
            slide,
            0.78,
            3.93,
            5.72,
            1.52,
            "Giai đoạn nền · Open Images",
            f"{train_summary['training_images']:,} train / "
            f"{train_summary['validation_images']:,} validation · "
            f"{train_summary['epochs']} epoch · lr={train_summary['learning_rate']:g}.",
            accent=BLUE,
            body_size=12,
        )
        shared._card(
            slide,
            6.78,
            3.93,
            5.72,
            1.52,
            "Giai đoạn thích nghi · ảnh tường",
            f"{wall_summary['training_images']} train / {wall_summary['validation_images']} validation / "
            f"{wall_test['cases']} test · {wall_summary['epochs']} epoch · "
            f"lr={wall_summary['learning_rate']:g}; chọn epoch theo validation PSNR.",
            accent=GREEN,
            body_size=12,
        )
        shared._text(
            slide,
            0.9,
            5.78,
            11.5,
            0.5,
            "Đây là fine-tune generator TorchScript với masked L1, không phải toàn bộ recipe huấn luyện gốc của LaMa.",
            size=11.5,
            color=MUTED,
            align=PP_ALIGN.CENTER,
        )
        _notes(
            slide,
            "Ở mỗi lượt train, ảnh sạch được crop/augment, tạo một mask ngẫu nhiên, đưa ảnh và mask vào LaMa. "
            "Loss masked L1 chỉ so sánh pixel trong vùng mask; Adam cập nhật trọng số. Validation không cập nhật trọng số, "
            "mà dùng để chọn checkpoint. Đây là pilot fine-tune khả thi, không phải tái hiện đầy đủ recipe gốc của LaMa.",
        )

        # 12. Training validation before-after
        slide = shared._slide(prs, "11 · Kết quả validation trước và sau train", 12)
        slide.shapes.add_picture(
            str(training_chart),
            Inches(0.5),
            Inches(1.43),
            width=Inches(7.15),
        )
        shared._card(
            slide,
            7.85,
            1.50,
            4.75,
            1.72,
            "Fine-tune 2.500 ảnh",
            f"PSNR mask {_format(train_summary['before']['masked_psnr_db'])} → "
            f"{_format(train_summary['after']['masked_psnr_db'])} dB\n"
            f"SSIM {_format(train_summary['before']['masked_ssim'], 4)} → "
            f"{_format(train_summary['after']['masked_ssim'], 4)}",
            accent=BLUE,
            body_size=11.2,
        )
        shared._card(
            slide,
            7.85,
            3.48,
            4.75,
            1.72,
            "Fine-tune 150 ảnh tường",
            f"PSNR mask {_format(wall_summary['before']['masked_psnr_db'])} → "
            f"{_format(wall_summary['after']['masked_psnr_db'])} dB\n"
            f"SSIM {_format(wall_summary['before']['masked_ssim'], 4)} → "
            f"{_format(wall_summary['after']['masked_ssim'], 4)}",
            accent=GREEN,
            body_size=11.2,
        )
        shared._text(
            slide,
            0.8,
            5.82,
            11.8,
            0.55,
            "Hai validation set khác nhau: chỉ so sánh before/after trong từng giai đoạn, không so sánh trực tiếp số tuyệt đối.",
            size=11.3,
            color=NAVY,
            bold=True,
            align=PP_ALIGN.CENTER,
        )
        _notes(
            slide,
            "Fine-tune 2.500 ảnh tăng PSNR validation khoảng 1,017 dB và SSIM khoảng 0,0382. "
            "Fine-tune 150 ảnh tường trên validation của riêng nó chỉ tăng khoảng 0,032 dB và 0,00004 SSIM. "
            "Hai validation set khác nhau nên không so sánh số tuyệt đối giữa chúng.",
        )

        # 13. Visual example
        slide = shared._slide(prs, "12 · Một ảnh benchmark qua các bước khôi phục", 13)
        panels = (
            ("Ảnh sạch / reference", "reference.png"),
            ("Ảnh bị khuyết", "damaged.png"),
            ("Mask", "mask.png"),
            ("Telea", "Telea.png"),
            ("Navier–Stokes", "Navier-Stokes.png"),
            ("LaMa + 2.500 + 150", "LaMa_+_2.500_+_150_tường.png"),
        )
        panel_width = 3.85
        panel_height = 2.0
        for index, (label, filename) in enumerate(panels):
            row, column = divmod(index, 3)
            x = 0.66 + column * 4.08
            y = 1.42 + row * 2.27
            shared._box(slide, x, y, panel_width, panel_height, fill=WHITE)
            _add_image_fit(
                slide,
                sample_dir / filename,
                x + 0.08,
                y + 0.08,
                panel_width - 0.16,
                1.56,
            )
            shared._text(
                slide,
                x + 0.08,
                y + 1.68,
                panel_width - 0.16,
                0.24,
                label,
                size=10.5,
                color=NAVY,
                bold=True,
                align=PP_ALIGN.CENTER,
            )
        shared._text(
            slide,
            0.72,
            6.06,
            11.95,
            0.5,
            sample_credit,
            size=7.6,
            color=MUTED,
            align=PP_ALIGN.CENTER,
        )
        _notes(
            slide,
            "Đây là một ảnh mẫu từ tập benchmark. Reference là ảnh sạch để đối chiếu; input có vùng đen theo mask; "
            "các ảnh hàng dưới là kết quả từ cùng một mask. Một ảnh mẫu giúp nhìn quy trình, nhưng kết luận phải dựa trên cả 2.500 ảnh.",
        )

        # 14. Benchmark quality results
        slide = shared._slide(prs, "13 · Kết quả chất lượng trên benchmark 2.500 ảnh", 14)
        slide.shapes.add_picture(
            str(quality_chart),
            Inches(0.45),
            Inches(1.36),
            width=Inches(8.55),
        )
        table_rows = [["Phương pháp", "N", "PSNR mask / SSIM"]]
        for method in METHODS:
            values = summary[method]
            table_rows.append(
                [
                    METHOD_LABELS[method],
                    f"{values['successful_cases']}/2500",
                    f"{_format(values['mean_masked_psnr_db'])} dB / "
                    f"{_format(values['mean_masked_ssim'], 4)}",
                ]
            )
        shared._table(slide, table_rows, 9.0, 1.75, 3.9, 3.65)
        shared._text(
            slide,
            0.8,
            6.18,
            11.8,
            0.42,
            "12.500/12.500 lượt thành công · cùng 2.500 ảnh · cùng mask · masked PSNR/SSIM là chỉ số chính.",
            size=11.3,
            color=NAVY,
            bold=True,
            align=PP_ALIGN.CENTER,
        )
        _notes(
            slide,
            "LaMa pretrained đạt 21,238 dB masked PSNR. Fine-tune trên dữ liệu nền tăng lên 22,161 dB. "
            "Sau khi thêm 150 ảnh tường đạt 22,197 dB. Telea và Navier–Stokes khoảng 19,22 dB. "
            "Mỗi phương pháp có đủ 2.500 kết quả thành công.",
        )

        # 15. Runtime
        slide = shared._slide(prs, "14 · Đánh đổi giữa chất lượng và tốc độ", 15)
        slide.shapes.add_picture(
            str(runtime_chart),
            Inches(0.45),
            Inches(1.45),
            width=Inches(7.25),
        )
        fastest = min(summary["Telea"]["mean_seconds"], summary["Navier-Stokes"]["mean_seconds"])
        tuned_lama = summary["LaMa + 2.500 train"]["mean_seconds"]
        ratio = tuned_lama / fastest
        shared._card(
            slide,
            7.88,
            1.65,
            4.68,
            1.65,
            "Telea / Navier–Stokes",
            f"{summary['Telea']['mean_seconds']:.3f} / "
            f"{summary['Navier-Stokes']['mean_seconds']:.3f} giây mỗi ảnh.\n"
            "Rất nhanh; chất lượng mask thấp hơn LaMa trên tập này.",
            accent=BLUE,
            body_size=11.2,
        )
        shared._card(
            slide,
            7.88,
            3.62,
            4.68,
            1.65,
            "LaMa fine-tuned",
            f"{tuned_lama:.3f} giây mỗi ảnh, khoảng {ratio:.0f} lần chậm hơn baseline nhanh nhất.",
            accent=GREEN,
            body_size=11.2,
        )
        shared._text(
            slide,
            0.82,
            6.02,
            11.7,
            0.7,
            "Benchmark đo forward pass đã warm-up; loại trừ nạp checkpoint, tiền xử lý và khởi động IOPaint CLI. "
            "Thời gian bấm chạy trong ứng dụng có thể khác.",
            size=10.8,
            color=MUTED,
            align=PP_ALIGN.CENTER,
        )
        _notes(
            slide,
            "LaMa có chất lượng cao nhất nhưng chậm hơn đáng kể trên CPU. Thời gian trong benchmark chỉ tính forward pass "
            "đã warm-up; không phải thời gian toàn bộ UI hoặc khởi động CLI. Vì thế cần nói rõ phạm vi đo, không so trực tiếp "
            "với thời gian tương tác nếu khác cách đo.",
        )

        # 16. Personal data impact
        slide = shared._slide(prs, "15 · 150 ảnh tường có cải thiện mô hình không?", 16)
        general_psnr = paired["comparisons"]["LaMa + 2.500 + 150 tường"]["masked_psnr_db"]
        general_ssim = paired["comparisons"]["LaMa + 2.500 + 150 tường"]["masked_ssim"]
        shared._card(
            slide,
            0.72,
            1.52,
            5.78,
            2.35,
            "Benchmark tổng quát · 2.500 ảnh",
            f"Δ PSNR = {_format(general_psnr['mean_delta'], 4)} dB\n"
            f"CI 95% [{_format(general_psnr['ci95_t'][0], 4)}; "
            f"{_format(general_psnr['ci95_t'][1], 4)}]\n"
            f"Δ SSIM = {_format(general_ssim['mean_delta'], 6)}\n"
            "CI loại 0 nhưng mức tăng tuyệt đối rất nhỏ.",
            accent=GREEN,
            body_size=11.5,
        )
        shared._card(
            slide,
            6.78,
            1.52,
            5.78,
            2.35,
            "Test riêng · 23 ảnh tường",
            f"Δ PSNR = {_format(wall_test_delta['masked_psnr_db']['mean_delta'], 4)} dB\n"
            f"CI 95% [{_format(wall_test_delta['masked_psnr_db']['ci95_t'][0], 4)}; "
            f"{_format(wall_test_delta['masked_psnr_db']['ci95_t'][1], 4)}]\n"
            "CI chứa 0; chưa chứng minh tăng đáng tin cậy riêng cho ảnh tường.",
            accent=ORANGE,
            body_size=11.5,
        )
        shared._text(
            slide,
            0.86,
            4.42,
            11.6,
            1.08,
            "Kết luận: bộ dữ liệu cá nhân đã được đưa vào fine-tune. Trên ảnh tổng quát có tín hiệu tăng nhỏ; "
            "test tường còn ít ảnh nên chưa đủ bằng chứng khẳng định cải thiện cho đúng miền tường.",
            size=15,
            color=NAVY,
            bold=True,
            align=PP_ALIGN.CENTER,
        )
        _notes(
            slide,
            "Không trả lời đơn giản là tăng hoặc không tăng. Trên 2.500 ảnh tổng quát, paired CI không chứa 0, "
            "nhưng PSNR chỉ tăng khoảng 0,036 dB và SSIM khoảng 0,000139. Trên test 23 ảnh tường, CI PSNR chứa 0. "
            "Vì vậy có tín hiệu thống kê rất nhỏ trên tập tổng quát, nhưng chưa đủ chứng minh hiệu quả chuyên biệt cho ảnh tường.",
        )

        # 17. Individual contribution
        slide = shared._slide(prs, "16 · Đóng góp cá nhân của em vào đề tài", 17)
        contributions = (
            (
                "Bộ dữ liệu",
                "Tự tìm/sàng lọc 150 ảnh tường trên Openverse; lưu tác giả, URL và license theo từng ảnh.",
                BLUE,
            ),
            (
                "Kết hợp thuật toán",
                "Đưa Telea, Navier–Stokes và LaMa vào cùng ứng dụng, dùng chung ảnh/mask để chạy và so sánh.",
                ORANGE,
            ),
            (
                "Giao diện Streamlit",
                "Tải ảnh, vẽ mask, chọn phương pháp/thiết bị, xem kết quả, PSNR/SSIM và tải PNG/CSV.",
                TEAL,
            ),
            (
                "Huấn luyện và đánh giá",
                "Xây dựng pipeline fine-tune, tạo mask tái lập, giữ riêng benchmark và báo cáo metric/CI.",
                GREEN,
            ),
        )
        for index, (title, body, color) in enumerate(contributions):
            row, column = divmod(index, 2)
            shared._card(
                slide,
                0.72 + column * 6.06,
                1.52 + row * 2.05,
                5.78,
                1.72,
                title,
                body,
                accent=color,
                body_size=11.5,
            )
        shared._text(
            slide,
            0.9,
            5.92,
            11.5,
            0.55,
            "Đóng góp là dữ liệu, tích hợp, pipeline và kiểm chứng; không nhận mình là tác giả thuật toán gốc.",
            size=12,
            color=NAVY,
            bold=True,
            align=PP_ALIGN.CENTER,
        )
        _notes(
            slide,
            "Nêu đóng góp cá nhân theo việc cụ thể: em sưu tầm bộ ảnh có attribution, kết hợp các thuật toán trong ứng dụng, "
            "xây giao diện, tổ chức pipeline train và đánh giá. Telea/NS là thuật toán OpenCV, LaMa là mô hình có sẵn; "
            "đóng góp không phải phát minh lại các thuật toán đó.",
        )

        # 18. Metrics and limitations
        slide = shared._slide(prs, "17 · Chỉ số phù hợp và giới hạn của kết quả", 18)
        shared._card(
            slide,
            0.72,
            1.48,
            5.78,
            2.15,
            "Báo cáo chỉ số nào?",
            "• Masked PSNR: sai khác pixel ở vùng cần lấp; cao hơn thường tốt hơn.\n"
            "• Masked SSIM: tương đồng cấu trúc ở vùng lấp; gần 1 tốt hơn.\n"
            "• Thời gian inference: báo rõ thiết bị và phần được tính.",
            accent=BLUE,
            body_size=11.5,
        )
        shared._card(
            slide,
            6.78,
            1.48,
            5.78,
            2.15,
            "Vì sao không dùng Accuracy/F1/confusion matrix?",
            "Đây là bài toán dự đoán giá trị pixel liên tục, không phân loại nhãn rời rạc. PSNR/SSIM và thời gian phù hợp hơn.",
            accent=TEAL,
            body_size=12,
        )
        shared._card(
            slide,
            0.72,
            4.0,
            11.84,
            1.55,
            "Giới hạn cần nói rõ",
            "Một mask tổng hợp/ảnh; ảnh benchmark bị center-crop về 256×256; test tường độc lập chỉ 23 ảnh; "
            "fine-tune dùng masked L1 đơn giản; CPU làm LaMa chậm. Kết quả phụ thuộc loại ảnh, mask và độ phân giải.",
            accent=ORANGE,
            body_size=12,
        )
        shared._text(
            slide,
            0.9,
            5.9,
            11.5,
            0.5,
            "Hướng tiếp: tăng test tường độc lập, thử nhiều mask/độ phân giải và đánh giá trên ảnh thực bị che khuất.",
            size=11.5,
            color=MUTED,
            align=PP_ALIGN.CENTER,
        )
        _notes(
            slide,
            "Accuracy/Precision/Recall/F1/confusion matrix dùng cho phân loại, không đo trực tiếp chất lượng tái tạo pixel. "
            "PSNR và SSIM cần reference sạch. Cần nêu giới hạn: mask tổng hợp, 256 pixel, test tường nhỏ và mô hình chạy CPU.",
        )

        # 19. Conclusion
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        slide.background.fill.solid()
        slide.background.fill.fore_color.rgb = NAVY
        shared._text(
            slide,
            0.8,
            0.72,
            11.8,
            0.75,
            "KẾT LUẬN",
            size=28,
            color=WHITE,
            bold=True,
            align=PP_ALIGN.CENTER,
        )
        shared._text(
            slide,
            1.05,
            2.0,
            11.2,
            2.05,
            "Em đã xây dựng ứng dụng Streamlit kết hợp ba phương pháp, "
            "tự sưu tầm 150 ảnh tường có nguồn/license, fine-tune LaMa "
            "và đánh giá trên 2.500 ảnh benchmark độc lập.",
            size=19,
            color=RGBColor(220, 238, 241),
            align=PP_ALIGN.CENTER,
        )
        shared._text(
            slide,
            1.12,
            4.55,
            11.0,
            1.05,
            "LaMa fine-tune cho chất lượng cao hơn; phần tăng thêm từ 150 ảnh nhỏ, "
            "và cần thêm test tường để khẳng định chắc chắn.",
            size=17,
            color=RGBColor(180, 226, 218),
            bold=True,
            align=PP_ALIGN.CENTER,
        )
        shared._text(
            slide,
            1.1,
            6.35,
            11.1,
            0.45,
            "Em xin cảm ơn thầy/cô và các bạn đã lắng nghe.",
            size=13,
            color=WHITE,
            align=PP_ALIGN.CENTER,
        )
        _notes(
            slide,
            "Kết lại bằng ba ý: ứng dụng đã hoạt động và cho chọn thuật toán; em có đóng góp bộ ảnh tường cùng giao diện/pipeline; "
            "kết quả LaMa tăng sau fine-tune nhưng mức tăng của 150 ảnh cần được diễn giải thận trọng do test tường nhỏ.",
        )

    prs.save(OUTPUT)
    return OUTPUT


if __name__ == "__main__":
    build_presentation()
    print(OUTPUT.name)
