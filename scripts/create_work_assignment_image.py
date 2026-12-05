"""Create a 16:9 Vietnamese work-assignment infographic."""

from pathlib import Path
from textwrap import wrap

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "Phan_cong_cong_viec_nhom.png"
WIDTH, HEIGHT = 1600, 900
FONT_DIR = Path(r"C:\Windows\Fonts")

NAVY = "#142A42"
TEAL = "#0D7471"
BLUE = "#306CAA"
ORANGE = "#E28A34"
INK = "#243445"
MUTED = "#5B6C7C"
BG = "#F3F7FA"
WHITE = "#FFFFFF"
LINE = "#D9E3E9"


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_DIR / name), size)


def draw_bullet(
    draw: ImageDraw.ImageDraw,
    text: str,
    x: int,
    y: int,
    max_width: int,
    *,
    color: str,
    text_font: ImageFont.FreeTypeFont,
) -> int:
    lines = wrap(text, width=44)
    while lines and draw.textbbox((0, 0), lines[0], font=text_font)[2] > max_width:
        lines = wrap(text, width=max(25, int(len(lines[0]) * 0.88)))
    draw.ellipse((x, y + 10, x + 12, y + 22), fill=color)
    for index, line in enumerate(lines):
        draw.text(
            (x + 28, y + index * 36),
            line,
            font=text_font,
            fill=INK,
        )
    return y + max(58, len(lines) * 36 + 20)


def main() -> None:
    image = Image.new("RGB", (WIDTH, HEIGHT), BG)
    draw = ImageDraw.Draw(image)

    draw.rectangle((0, 0, WIDTH, 205), fill=NAVY)
    draw.rectangle((0, 0, 18, HEIGHT), fill=TEAL)
    draw.text((82, 45), "PHÂN CÔNG CÔNG VIỆC", font=font("seguisb.ttf", 46), fill=WHITE)
    draw.text(
        (86, 116),
        "Đề tài Image Inpainting  |  1 thành viên phụ trách chính – 1 thành viên hỗ trợ",
        font=font("segoeui.ttf", 23),
        fill="#DCE8F0",
    )

    cards = [
        {
            "x": 82,
            "accent": BLUE,
            "role": "Vũ Văn Nam",
            
            "items": [
                "Thiết kế luồng và kiến trúc ứng dụng",
                "Xây dựng giao diện; tích hợp Telea, Navier–Stokes và LaMa",
                "Sửa lỗi, kiểm thử tổng thể và hoàn thiện chương trình",
            ],
        },
        {
            "x": 822,
            "accent": ORANGE,
            "role": "Tống Ngọc tuyển",
        
            "items": [
                "Hỗ trợ chuẩn bị dữ liệu, kiểm tra nguồn và giấy phép ảnh",
                "Chạy kiểm thử / benchmark theo quy trình đã thống nhất",
                "Tổng hợp PSNR, SSIM, thời gian; chuẩn bị biểu đồ và tài liệu",
            ],
        },
    ]

    for card in cards:
        x = card["x"]
        draw.rounded_rectangle(
            (x, 250, x + 696, 650),
            radius=26,
            fill=WHITE,
            outline=LINE,
            width=2,
        )
        draw.rounded_rectangle(
            (x, 250, x + 14, 650),
            radius=7,
            fill=card["accent"],
        )
        draw.text(
            (x + 42, 282),
            card["role"],
            font=font("seguisb.ttf", 28),
            fill=NAVY,
        )
        draw.rounded_rectangle(
            (x + 530, 274, x + 652, 326),
            radius=18,
            fill=card["accent"],
        )
        draw.text(
            (x + 552, 281),
            card["share"],
            font=font("seguisb.ttf", 26),
            fill=WHITE,
        )
        y = 365
        for item in card["items"]:
            y = draw_bullet(
                draw,
                item,
                x + 42,
                y,
                560,
                color=card["accent"],
                text_font=font("segoeui.ttf", 22),
            )

    draw.rounded_rectangle(
        (82, 690, 1518, 808),
        radius=24,
        fill=NAVY,
    )
    draw.text(
        (116, 712),
        "CẢ HAI CÙNG LÀM",
        font=font("seguisb.ttf", 22),
        fill="#8CDED0",
    )
    draw.text(
        (116, 750),
        "Đối chiếu kết quả, thống nhất nội dung báo cáo và cùng chuẩn bị trả lời câu hỏi.",
        font=font("segoeui.ttf", 23),
        fill=WHITE,
    )
    draw.text(
        (84, 839),
        "Tỷ lệ chỉ mang tính tham khảo; báo cáo đúng phần việc mỗi thành viên thực sự đảm nhiệm.",
        font=font("segoeui.ttf", 18),
        fill=MUTED,
    )
    image.save(OUTPUT, format="PNG", optimize=True)
    print(OUTPUT)


if __name__ == "__main__":
    main()
