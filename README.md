# IMAGE INPAINTING - IMAGE RESTORATION SYSTEM

Đồ án xây dựng ứng dụng khôi phục vùng ảnh bị mất hoặc che khuất bằng Image
Inpainting. Dự án được chia thành các giai đoạn để giữ phần giao diện, tiền xử
lý, thuật toán và đánh giá độc lập.

## Kiến trúc dự kiến

```text
Image_Inpainting_Project/
├── app.py
├── requirements.txt
├── requirements-lama.txt
├── algorithms/          # Telea, Navier-Stokes, bộ điều hợp LaMa
├── preprocessing/       # Đọc ảnh và chuẩn hóa mask
├── evaluation/          # PSNR, SSIM và so sánh thuật toán
├── training/            # Thử nghiệm fine-tune generator LaMa
├── utils/               # Tiện ích ảnh dùng chung
├── models/lama/         # Thư mục dữ liệu model, không commit checkpoint
├── .venv-lama/          # Môi trường IOPaint riêng, không dùng chung với app
├── dataset/
│   ├── original/        # Ảnh tham chiếu nguyên bản để đánh giá
│   └── masks/           # Mask mẫu
├── scripts/             # Chuẩn bị bộ ảnh mẫu có manifest nguồn
└── results/             # Kết quả benchmark, ảnh hỏng, mask, ảnh đầu ra, CSV
```

Giai đoạn 1 tạo bộ khung và thiết lập môi trường. Giai đoạn 2 bổ sung bộ đọc
ảnh, chuẩn hóa mask và hai thuật toán OpenCV. Giai đoạn 3 tích hợp LaMa pretrained;
giai đoạn 4 cung cấp giao diện Streamlit để tải ảnh, vẽ mask, chọn thuật toán,
xem kết quả và tải ảnh đã khôi phục.

## Tương thích và lựa chọn công nghệ

- Các thư viện trong `requirements.txt` tương thích Python 3.10 trở lên. Máy
  hiện có Python 3.12, nên môi trường dự án được cài và kiểm tra trên Python
  3.12. Python 3.10 đã hết thời gian hỗ trợ bảo mật; nếu môn học bắt buộc đúng
  phiên bản đó, cần cài riêng Python 3.10 và tạo lại `.venv` bằng `py -3.10`.
- Dự án ghim `streamlit-drawable-canvas` ở nhánh 0.9.x, dùng API component v1.
  Thử import bản 0.13.0 (API v2) trên Streamlit 1.66.1 gây lỗi yêu cầu khai báo
  `asset_dir` của component trong `pyproject.toml`; do đó giao diện hiện dùng
  bản 0.9.3. Streamlit 1.66 đã bỏ helper URL ảnh mà bản canvas này gọi, nên
  `utils/canvas_compat.py` chuyển tiếp sang helper hiện hành. Ảnh nền được hiển
  thị trên canvas; dữ liệu RGBA trả về chỉ chứa nét vẽ và kênh alpha được dùng
  để tạo mask trước khi quy đổi về kích thước ảnh gốc.
- OpenCV chạy các thuật toán cổ điển trên CPU. PyTorch không cài trong bộ phụ
  thuộc cơ bản để tránh tải lớn và khác biệt giữa CPU/CUDA.
- LaMa sử dụng mô hình pretrained qua IOPaint 1.6.0, dự án công bố CLI
  `iopaint run --model=lama ...` và tự tải model nếu chưa có. Bộ điều hợp ở
  `algorithms/lama.py` gọi CLI không dùng shell, lưu input RGB/mask grayscale,
  đọc output về BGR và khôi phục nguyên vẹn pixel bên ngoài mask. Nếu CLI hoặc
  tải model lỗi, hàm báo lỗi rõ ràng; không thay thế bằng OpenCV.
- IOPaint/PyTorch được để trong `requirements-lama.txt` tùy chọn và phải cài
  vào `.venv-lama` riêng. IOPaint 1.6.0 pin Pillow 9.5.0, khác dải Pillow>=10
  của ứng dụng cơ bản; cài chung có thể làm hỏng môi trường cơ bản. Thiết bị
  `auto` kiểm tra CUDA bằng chính PyTorch trong môi trường IOPaint; cũng có thể
  chỉ định `cpu` hoặc `cuda`.

Thông tin tương thích được đối chiếu từ tài liệu dự án:

- [Drawable Canvas - PyPI](https://pypi.org/project/streamlit-drawable-canvas/)
- [Streamlit - PyPI](https://pypi.org/project/streamlit/)
- [IOPaint - PyPI và hướng dẫn CLI/model](https://pypi.org/project/iopaint/)
- [IOPaint LaMa model](https://www.iopaint.com/models/erase/lama)
- [LaMa paper và mã nguồn gốc](https://github.com/saic-mdal/lama)
- [PyTorch - chọn lệnh cài đặt](https://pytorch.org/get-started/locally/)

> Môi trường `.venv` ở thư mục dự án là môi trường riêng, chạy Python 3.12.
> Không dùng chung `.venv` ở thư mục cha vì đó là môi trường của các bài tập
> khác.

## Cài đặt môi trường trên Windows

Mở PowerShell tại thư mục `Image_Inpainting_Project`.

1. Kiểm tra Python 3.12:

   ```powershell
   py -0p
   py -3.12 --version
   ```

   Nếu chưa có Python 3.12, cài bản Windows x64 từ
   [python.org](https://www.python.org/downloads/), sau đó mở lại PowerShell.

2. Tạo và kích hoạt môi trường riêng:

   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python --version
   ```

   Nếu PowerShell chặn script kích hoạt, chỉ cho phép trong cửa sổ hiện tại:

   ```powershell
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   .\.venv\Scripts\Activate.ps1
   ```

3. Cài phụ thuộc cơ bản (đã thực hiện trong môi trường dự án):

   ```powershell
   $env:PYTHONUTF8 = '1'
   python -m pip install --upgrade pip
   python -m pip install -r requirements.txt
   ```

4. Kiểm tra các thư viện:

   ```powershell
   python -c "import cv2, numpy, PIL, streamlit, skimage, pandas, matplotlib; print('OpenCV', cv2.__version__); print('NumPy', numpy.__version__); print('Streamlit', streamlit.__version__); print('scikit-image', skimage.__version__); print('Pandas', pandas.__version__)"
   python -m pip check
   ```

Giai đoạn 1 chỉ cài phụ thuộc cơ bản. Cài IOPaint/PyTorch theo mục Giai đoạn 3
bên dưới, trong môi trường `.venv-lama` tách biệt để giữ nguyên các gói ứng dụng.

## Kiểm tra Giai đoạn 2

Từ PowerShell tại thư mục dự án, kích hoạt `.venv` rồi chạy:

```powershell
python -m unittest discover -s tests -v
```

Bộ kiểm thử bao gồm ảnh grayscale/màu, ảnh lớn, mask rỗng/nhỏ/vừa/lớn/chữ
nhật/tự do, mask sai kích thước, dữ liệu ảnh không hợp lệ, bảo toàn ảnh gốc và
pixel ngoài vùng mask.

Các module được bổ sung:

- `preprocessing/image_loader.py`: `load_image(...)` đọc ảnh thành `uint8`; ảnh
  màu trả về theo BGR, ảnh xám giữ dạng grayscale. Có thể đặt `max_dimension`
  để thu nhỏ ảnh mà vẫn giữ tỉ lệ.
- `preprocessing/mask_processor.py`: `load_mask(...)`,
  `normalize_mask(...)` và `resize_mask(...)` tạo mask 1 kênh chỉ có giá trị
  0/255. Kích thước mask không khớp sẽ báo lỗi; nếu đã resize ảnh, resize mask
  riêng bằng nearest-neighbor tới cùng `(height, width)`.
- `algorithms/telea.py`: `telea_inpainting(image, mask, radius=3)`.
- `algorithms/navier_stokes.py`:
  `navier_stokes_inpainting(image, mask, radius=3)`.

Hai thuật toán nhận ảnh `uint8` grayscale hoặc BGR, mask trắng là vùng khôi
phục. Chúng không sửa ảnh gốc và bảo toàn pixel bên ngoài mask. Nếu đầu vào
không hợp lệ, kích thước không khớp hoặc radius không dương, hàm báo lỗi thay
vì âm thầm bỏ qua.

## Giai đoạn 3: cài IOPaint/LaMa (tùy chọn)

IOPaint 1.6.0 yêu cầu Pillow 9.5.0 trong khi ứng dụng cơ bản dùng Pillow 10+,
vì vậy **không cài `requirements-lama.txt` vào `.venv` của ứng dụng**. Tạo môi
trường riêng trên Windows:

```powershell
Set-Location 'D:\Xử lý ảnh và tgmt\Image_Inpainting_Project'
py -3.12 -m venv .venv-lama
.\.venv-lama\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-lama.txt
python -m pip check
iopaint --help
```

Mặc định dùng CPU, không cần cài CUDA. Với GPU NVIDIA, trước tiên mở
[bộ chọn lệnh cài PyTorch chính thức](https://pytorch.org/get-started/locally/),
chọn Windows/Pip/Python/CUDA đúng với máy, chạy lệnh cài PyTorch trong
`.venv-lama`, sau đó cài `requirements-lama.txt`. Kiểm tra thiết bị bằng:

```powershell
python -c "import torch; print(torch.__version__); print('CUDA:', torch.cuda.is_available())"
```

Khi chạy `lama_inpainting(...)`, IOPaint tải model `lama` nếu chưa có. Trên
Windows, model lưu mặc định tại
`%LOCALAPPDATA%\Image_Inpainting_Project\models\lama` vì PyTorch TorchScript
không mở được checkpoint khi đường dẫn chứa Unicode; trên hệ điều hành khác
model lưu trong `~/.cache/Image_Inpainting_Project/models/lama`. Có thể đặt
`IMAGE_INPAINTING_LAMA_MODEL_DIR` để chọn thư mục khác (trên Windows đường dẫn
phải dùng ký tự ASCII). Thư mục `models/lama/` trong dự án giữ làm vị trí cấu
trúc, checkpoint tải về không được commit. Kết quả model không được giả lập
bằng OpenCV. Có thể kiểm tra thiết bị từ Python bằng `get_lama_device("auto")`,
hoặc chỉ định `lama_inpainting(image, mask, device="cpu")` / `device="cuda"`.
IOPaint 1.6.0 định nghĩa checkpoint là
[big-lama.pt](https://github.com/Sanster/models/releases/download/add_big_lama/big-lama.pt)
và tự kiểm tra MD5 trước khi dùng; không cần tải checkpoint từ đường dẫn tự
đặt.

Smoke test CPU từ môi trường ứng dụng (LaMa sẽ chạy trong `.venv-lama`):

```powershell
.\.venv\Scripts\python.exe -c "import cv2, numpy as np; from algorithms.lama import get_lama_device, lama_inpainting; image=np.full((128,128,3),180,dtype=np.uint8); mask=np.zeros((128,128),dtype=np.uint8); cv2.rectangle(mask,(40,40),(88,88),255,-1); result=lama_inpainting(image,mask); print('device:',get_lama_device()); print('shape:',result.shape); print('outside mask preserved:',np.array_equal(result[mask==0],image[mask==0]))"
```

Kết quả mong đợi: thiết bị `cpu` nếu không có GPU CUDA, kích thước `(128, 128,
3)` và `outside mask preserved: True`. Lần đầu có thể mất thời gian tải model.

### Pilot fine-tune LaMa trên CPU

Checkpoint `big-lama.pt` của IOPaint là TorchScript generator, không phải
checkpoint Lightning đầy đủ để resume toàn bộ recipe LaMa (discriminator,
optimizer và loss gốc). Dự án có pilot supervised fine-tuning dùng masked L1
để kiểm chứng generator nhận gradient, cập nhật được trọng số và xuất lại
checkpoint TorchScript có thể nạp bằng IOPaint. Đây là thử nghiệm khả thi kỹ
thuật, chưa thay thế việc fine-tune đầy đủ theo recipe gốc.

Chạy thử nhanh trên 64 ảnh đã có trong Open Images train split:

```powershell
.\.venv-lama\Scripts\python.exe -m training.finetune_lama `
  --limit 64 --epochs 1 --image-size 64 --batch-size 1 `
  --validation-fraction 0.25 --learning-rate 0.00001 --device cpu `
  --output-dir results\lama_finetune_pilot
```

Lần chạy đã kiểm chứng trên máy này dùng 48 ảnh train / 16 validation, mất
khoảng 37 giây. Trên cùng 16 ảnh/mask validation, PSNR vùng mask tăng từ
19,913 lên 20,057 dB và SSIM từ 0,7266 lên 0,7305; 533 tensor tham số đều
thay đổi. Mô hình sau train lưu/nạp lại được và chạy qua IOPaint, giữ nguyên
pixel ngoài mask. Đây chỉ là pilot 64×64 với một epoch và masked L1; mức tăng
nhỏ trên tập validation này **không chứng minh** mô hình sẽ tốt hơn ở độ phân
giải thực tế hoặc trên test độc lập.

Trên Windows, TorchScript không đọc được checkpoint qua đường dẫn có dấu
Unicode. Vì vậy pilot được sao chép vào
`%LOCALAPPDATA%\Image_Inpainting_Project\lama_finetune_pilot\lama_finetuned.pt`;
không ghi đè checkpoint LaMa gốc. Script nhận `--image-dir`, `--manifest`,
`--checkpoint` và `--output-dir` để có thể dùng bộ ảnh tự sưu tầm có manifest.

Để kiểm tra sơ bộ khả năng tổng quát hóa, pilot được so sánh với checkpoint
gốc trên 100 ảnh lấy cố định từ benchmark 500 ảnh giữ riêng, dùng cùng mask và
padding modulo 8 của LaMa. PSNR vùng mask trung bình tăng từ 21,394 lên
21,526 dB; SSIM tăng từ 0,6835 lên 0,6891. Pilot tốt hơn checkpoint gốc ở
96/100 ảnh theo cả hai chỉ số, nhưng mức tăng trung bình còn nhỏ. Kết quả này
ủng hộ việc chạy tiếp thí nghiệm lớn hơn, chưa đủ để kết luận cải thiện đáng
kể hoặc thay checkpoint đang dùng trong ứng dụng.

### Fine-tune trên toàn bộ subset 2.500 ảnh

Đã chạy thêm một epoch CPU ở 128×128, khởi tạo lại từ LaMa pretrained và dùng
masked L1. Lần chạy này chia 2.500 ảnh thành **1.875 train và 625 validation**
(tỉ lệ validation mặc định 25%); phần train mất khoảng 40,5 phút. Validation
nội bộ tăng từ PSNR vùng mask 19,328 lên 20,346 dB và SSIM từ 0,5775 lên
0,6157. Cả 533 tensor tham số đều thay đổi.

Trên cùng 100 ảnh/mask test giữ riêng đã dùng để so sánh pilot, LaMa sau khi
fine-tune trên 2.500 ảnh đạt PSNR vùng mask trung bình 22,249 dB và SSIM
0,7131; checkpoint gốc đạt 21,394 dB và 0,6835. Mô hình fine-tuned tốt hơn
checkpoint gốc ở 98/100 ảnh theo PSNR và 96/100 ảnh theo SSIM. Đây là kết quả
ban đầu của một epoch; cần thêm kiểm chứng và ảnh đúng lĩnh vực trước khi kết
luận khả năng cải thiện tổng quát. Checkpoint gốc không bị ghi đè.

Để chạy lại với 250 ảnh validation (90/10), dùng:

```powershell
.\.venv-lama\Scripts\python.exe -m training.finetune_lama `
  --checkpoint 'C:\Users\Admin\AppData\Local\Image_Inpainting_Project\models\lama\torch\hub\checkpoints\big-lama.pt' `
  --limit 2500 --epochs 1 --image-size 128 --batch-size 1 `
  --validation-fraction 0.1 --learning-rate 0.00001 --device cpu `
  --output-dir results\lama_finetune_2500
```

Lần chạy đã hoàn tất mất khoảng 47 phút tính cả validation và lưu checkpoint.
Sau khi train, đánh giá lại trên cùng 100 ảnh giữ riêng; chỉ tiếp tục với ảnh
tự sưu tầm nếu mô hình không suy giảm đáng kể trên test tổng quát.

Để chạy ứng dụng bằng checkpoint 2.500 ảnh trên Windows, mở PowerShell tại
thư mục dự án và đặt biến môi trường trong cùng cửa sổ trước khi khởi động:

```powershell
$env:LAMA_MODEL_URL = 'C:\Users\Admin\AppData\Local\Image_Inpainting_Project\lama_finetune_2500\lama_finetuned_2500.pt'
$env:LAMA_MODEL_MD5 = (Get-FileHash $env:LAMA_MODEL_URL -Algorithm MD5).Hash.ToLowerInvariant()
$env:TORCH_HOME = 'C:\Users\Admin\AppData\Local\Image_Inpainting_Project\lama_finetune_2500\torch'
& '.\.venv\Scripts\python.exe' -m streamlit run app.py
```

Trên Windows, checkpoint được sao chép sang đường dẫn ASCII và cache
`TORCH_HOME\hub\checkpoints\lama_finetuned_2500.pt`; không thay file
`big-lama.pt` gốc.

### Fine-tune tiếp với ảnh tường Openverse

Thử nghiệm dùng 150 ảnh tường bạn sưu tầm để đóng góp cho đề tài từ Openverse;
tôi đã hỗ trợ tìm kiếm và sàng lọc nguồn ảnh. Đây là bộ ảnh sưu tầm, không phải
ảnh bạn tự chụp. Để giữ test độc lập, 23 ảnh được tách theo nhóm tác giả; ảnh
thiếu tên tác giả được nhóm theo `source_url`. Các manifest và quy tắc chia được lưu tại
`dataset/wall_photos_openverse_150/curated/manifest_trainval.csv`,
`manifest_wall_test.csv` và `split_metadata.json`. Tập train/validation còn lại
được chia thành 105/22 ảnh. Checkpoint khởi tạo là mô hình đã fine-tune trên
2.500 ảnh; quá trình dùng masked L1 ở 128×128, 3 epoch, learning rate `3e-6`.
Script giữ lại checkpoint có PSNR vùng mask validation cao nhất (epoch 3), không
mặc định chọn epoch cuối.

| Tập đánh giá | Checkpoint 2.500 ảnh PSNR / SSIM | Checkpoint đã chọn PSNR / SSIM | Chênh lệch PSNR (CI 95%) |
|---|---:|---:|---:|
| 23 ảnh tường giữ riêng | 22,3373 / 0,586620 | 22,3675 / 0,586620 | +0,0302 dB (−0,0010 đến +0,0615) |
| 100 ảnh test tổng quát giữ riêng | 21,1005 / 0,631695 | 21,1447 / 0,632063 | +0,0441 dB (+0,0198 đến +0,0685) |

Trên test tường, CI của cả PSNR và SSIM chứa 0; vì vậy thử nghiệm này **chưa
chứng minh được** cải thiện đáng tin cậy trên ảnh tường. Trên test tổng quát,
PSNR tăng nhẹ nhưng CI của SSIM vẫn chứa 0. Bộ 150 ảnh là đóng góp sưu tầm của
bạn cho đề tài; khi trình bày nên ghi rõ Openverse là nguồn ảnh và phân biệt ảnh
sưu tầm với ảnh tự chụp. Chưa thể kết luận mô hình đã được cải thiện rõ rệt. Kết quả,
checkpoint được chọn, lịch sử train và CSV theo từng ảnh nằm trong
`results/lama_finetune_wall150_best/`. Bản sao checkpoint tại
`%LOCALAPPDATA%\Image_Inpainting_Project\lama_finetune_wall150_best\lama_finetuned.pt`
đã được xác minh có cùng SHA-256 và nạp được bằng TorchScript trên Windows;
checkpoint pretrained và checkpoint 2.500 ảnh vẫn được giữ nguyên.

Chạy lại với một thư mục kết quả mới (script không ghi đè thư mục đã có):

```powershell
.\.venv-lama\Scripts\python.exe -m training.finetune_lama `
  --checkpoint "$env:LOCALAPPDATA\Image_Inpainting_Project\lama_finetune_wall150\source_2500.pt" `
  --image-dir dataset\wall_photos_openverse_150\curated\original `
  --manifest dataset\wall_photos_openverse_150\curated\manifest_trainval.csv `
  --limit 127 --epochs 3 --image-size 128 --batch-size 1 `
  --validation-fraction 0.1732283464566929 --learning-rate 0.000003 `
  --seed 2026 --device cpu `
  --output-dir results\lama_finetune_wall150_best_rerun
```

### Fine-tune tiếp với 1.000 ảnh Openverse bổ sung

Đã tiếp tục fine-tune từ checkpoint Open Images 2.500 bằng bộ 1.000 ảnh ứng
viên sưu tầm qua Openverse. Bộ được chia cố định thành 900 train và 100
validation; 3 epoch, 128×128, batch 1, learning rate `3e-6`, CPU. Ảnh kiểm tra
tường gồm 23 ảnh đã giữ riêng theo nhóm tác giả; tập tổng quát gồm cùng 100 ảnh
test đã dùng ở thí nghiệm trước. Cả hai checkpoint nhận cùng ảnh/mask trong
mỗi tập.

| Tập đánh giá | Checkpoint Open Images PSNR / SSIM | Sau 1.000 ảnh ứng viên PSNR / SSIM | Chênh lệch trung bình |
|---|---:|---:|---:|
| 23 ảnh tường giữ riêng | 22,3373 / 0,586620 | 22,4599 / 0,592617 | +0,1226 dB / +0,00600 |
| 100 ảnh tổng quát giữ riêng | 21,1005 / 0,631695 | 21,1572 / 0,633641 | +0,0566 dB / +0,00195 |

Trong lần chạy này, bản mới cao điểm hơn ở 20/23 ảnh tường theo cả hai chỉ số;
trên tập tổng quát, cao hơn ở 65/100 ảnh theo PSNR và 73/100 theo SSIM. Khoảng
tin cậy paired 95% của các mức tăng trên các tập đánh giá này không chứa 0,
nhưng tập tường chỉ có 23 ảnh nên cần diễn giải thận trọng. Đây là kết quả của
thí nghiệm cụ thể, không đảm bảo tăng trên mọi ảnh. Bộ tải về là **ứng viên tự
sưu tầm qua mạng, không phải ảnh tự chụp hoặc 1.000 ảnh tường đã được duyệt
thủ công**; contact sheets cho thấy một số ảnh lệch chủ đề. Do đó không quy
toàn bộ thay đổi cho ảnh tường thuần túy; cần tiếp tục lọc bộ dữ liệu trước khi
đưa ra kết luận mạnh hơn.

Checkpoint, thông số, split manifests, kết quả paired theo từng ảnh và ví dụ
hình ảnh được lưu tại `results/lama_finetune_wall1000/`; nguồn/giấy phép của
ảnh nằm trong `dataset/wall_photos_openverse_extra_1000/manifest.csv`. Báo cáo
thử nghiệm chính là `comparison.json`, còn các ảnh minh họa là
`heldout_examples.png`.

### Fine-tune hỗn hợp với dữ liệu đóng góp

Để giữ tính tổng quát, checkpoint 2.500 ảnh được fine-tune tiếp trên hỗn hợp
2.500 ảnh Open Images tổng quát và 469 ảnh trong shortlist Openverse. Split cố
định theo seed 20261125 có 2.672 train / 297 validation; chạy 3 epoch ở 128×128,
batch 1, learning rate `3e-6`, CPU; chọn checkpoint theo PSNR validation.

| Tập đánh giá | LaMa gốc PSNR / SSIM | Sau 2.500 ảnh PSNR / SSIM | Sau fine-tune hỗn hợp PSNR / SSIM |
|---|---:|---:|---:|
| 100 ảnh tổng quát | 20,0323 / 0,591971 | 21,1005 / 0,631695 | 21,1570 / 0,635401 |
| 23 ảnh tường | 21,1341 / 0,540155 | 22,3373 / 0,586620 | 22,5085 / 0,595099 |

So với checkpoint 2.500 ảnh, mức thay đổi trên 100 ảnh tổng quát là
+0,0565 dB PSNR (CI 95%: −0,0038 đến +0,1169) và +0,00371 SSIM
(CI 95%: +0,00202 đến +0,00539). Trên 23 ảnh tường, mức tăng là
+0,1712 dB và +0,00848. Các tập đánh giá này đã được dùng trong thí nghiệm
trước, nên kết quả chỉ là bằng chứng phát triển, không phải đánh giá cuối trên
test mới. Shortlist 469 ảnh chỉ lọc theo metadata/tiêu đề, chưa được duyệt hết
bằng mắt; không khẳng định mức tăng sẽ lặp lại trên mọi ảnh.

Manifest hỗn hợp và báo cáo chuẩn bị ở
`dataset/mixed_general_wall_469/`; checkpoint, split, cấu hình, hash và kết quả
paired từng ảnh ở `results/lama_finetune_mixed_wall_469_retry/`.

### Fine-tune hỗn hợp với đủ 1.000 ảnh ứng viên

Theo mục tiêu dùng đủ bộ ảnh đóng góp, đã chạy thêm một thí nghiệm riêng trên
2.500 ảnh Open Images và toàn bộ 1.000 ảnh Openverse ứng viên. Split cố định
theo seed 20261126 có 3.150 train / 350 validation; trong đó 907 ảnh Openverse
train và 93 validation. Cấu hình fine-tune giữ nguyên: 3 epoch, 128×128,
batch 1, learning rate `3e-6`, CPU.

| Tập đánh giá | LaMa gốc PSNR / SSIM | Sau 2.500 ảnh PSNR / SSIM | Sau hỗn hợp đủ 1.000 ảnh PSNR / SSIM |
|---|---:|---:|---:|
| 100 ảnh tổng quát | 20,0323 / 0,591971 | 21,1005 / 0,631695 | 21,1637 / 0,636267 |
| 23 ảnh tường | 21,1341 / 0,540155 | 22,3373 / 0,586620 | 22,5684 / 0,597743 |

So với checkpoint 2.500 ảnh, mức tăng trên 100 ảnh tổng quát là +0,0632 dB
PSNR (CI 95%: +0,0014 đến +0,1250) và +0,00457 SSIM
(CI 95%: +0,00300 đến +0,00615). Trên 23 ảnh tường, mức tăng là +0,2310 dB
và +0,01112 SSIM. Đây là kết quả lần chạy cụ thể; hai tập đánh giá đã được
dùng ở thí nghiệm trước, và bộ Openverse vẫn là tập ứng viên chưa được duyệt
hết bằng mắt.

Manifest và split ở `dataset/mixed_general_wall_1000/`; checkpoint, hash,
cấu hình và so sánh năm checkpoint ở
`results/lama_finetune_mixed_wall_1000/`.

## Chạy ứng dụng

Luôn dùng môi trường `.venv` nằm trong chính thư mục dự án. Không dùng
`D:\Xử lý ảnh và tgmt\.venv` của các bài tập khác. Trong PowerShell:

```powershell
Set-Location -LiteralPath 'D:\Xử lý ảnh và tgmt\Image_Inpainting_Project'
& '.\.venv\Scripts\python.exe' -m streamlit run app.py
```

## Kiểm thử

Chạy bộ unit, integration và smoke test của giao diện:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Các integration test dùng ảnh tổng hợp, không cần tải thêm dữ liệu. Kiểm thử
inference LaMa thật được mô tả trong phần Giai đoạn 3.

## Cấu trúc dữ liệu và đánh giá

- Ảnh trong `dataset/original/` là ảnh tham chiếu nguyên bản; chỉ dùng để tính
  PSNR/SSIM khi tạo ảnh bị khuyết có kiểm soát và mask tương ứng.
- Không tính PSNR/SSIM bằng cách lấy ảnh đầu vào đã bị khuyết làm ảnh chuẩn.
- Đặt kết quả chạy và file CSV trong `results/`. Không đưa checkpoint model lớn
  vào Git.

### Giai đoạn 5: PSNR/SSIM và so sánh thuật toán

Trong ứng dụng, tải ảnh đầu vào bị khuyết và ảnh tham chiếu sạch có cùng kích
thước, cùng căn chỉnh. Vẽ mask cần khôi phục, sau đó xem PSNR/SSIM toàn ảnh và
riêng vùng mask cho một thuật toán, hoặc chọn **So sánh cả 3 thuật toán** để
chạy Telea, Navier-Stokes và LaMa trên cùng dữ liệu. Bảng so sánh gồm chỉ số
chất lượng, thời gian chạy và trạng thái lỗi từng thuật toán; có thể tải bảng
ra CSV. Nếu không có ảnh tham chiếu, ứng dụng chỉ so sánh thời gian và ảnh đầu
ra, không tự tính chỉ số chất lượng.

### Thực nghiệm hàng loạt có thể lặp lại

Thư mục `dataset/original/` hiện có thể được tạo từ sáu ảnh mẫu mà
`scikit-image` cung cấp (`astronaut`, `camera`, `chelsea`, `coins`, `coffee`,
`rocket`). Nguồn từng ảnh, API nguồn, trang tham khảo và ghi chú giấy phép được
lưu trong `dataset/manifest.csv`. Việc một ảnh có trong gói `scikit-image`
không tự động xác nhận quyền phân phối lại ảnh đó; kiểm tra điều khoản của
nguồn gốc trước khi công bố dataset.

Từ PowerShell tại thư mục dự án, chạy:

```powershell
.\.venv\Scripts\Activate.ps1
# Chỉ chạy khi chưa có dataset; thêm --force nếu muốn ghi đè ảnh mẫu.
python scripts\prepare_sample_dataset.py
python -m evaluation.benchmark --device cpu --max-dimension 512
```

Lệnh chuẩn bị dữ liệu không tải ảnh từ Internet; nó xuất các ảnh mẫu có sẵn
trong `scikit-image` đã cài và ghi manifest. Bộ ảnh mẫu hiện đã được tạo trong
workspace này. Với lần chạy sau muốn tạo lại các ảnh mẫu, thêm `--force` cho
script chuẩn bị. Benchmark mặc định tạo mask chữ
nhật và mask nét vẽ cố định theo seed, đặt pixel trong mask thành đen để tạo
ảnh khuyết, rồi chạy cùng input/mask qua Telea, Navier-Stokes và LaMa. Ảnh sạch
được giữ làm reference; ảnh đầu vào, mask, ảnh kết quả, cấu hình, CSV chi tiết
và CSV tổng hợp được ghi vào một thư mục mới dưới `results/`.

LaMa có thể cần tải checkpoint ở lần chạy đầu. Để kiểm tra nhanh hai phương
pháp OpenCV mà không gọi LaMa:

```powershell
python -m evaluation.benchmark --skip-lama
```

`results.csv` ghi từng ảnh/mask/thuật toán, nguồn dữ liệu, độ phủ mask, thời
gian, PSNR/SSIM và lỗi nếu có. `summary.csv` tổng hợp các lần chạy thành công;
`experiment.json` ghi seed, kích thước, phương pháp và quy trình tạo ảnh hỏng.
Không dùng kết quả lỗi hoặc bộ ảnh mẫu nhỏ này để khẳng định phổ quát thuật
toán nào tốt nhất. Có thể thay ảnh trong dataset bằng ảnh có nguồn và giấy phép
đã xác minh, đồng thời cập nhật `dataset/manifest.csv`.

Lượt chạy kiểm chứng cục bộ ngày 2026-11-11 dùng 6 ảnh mẫu × 2 loại mask
(12 trường hợp cho mỗi thuật toán), tối đa 256 px, radius 3 và CPU. Cả 3
phương pháp hoàn tất 12/12 trường hợp. Các số dưới đây là trung bình của lượt
chạy này; thời gian LaMa tính cả khởi chạy IOPaint cho từng trường hợp:

| Phương pháp | Thời gian TB (s) | PSNR toàn ảnh (dB) | PSNR vùng mask (dB) | SSIM toàn ảnh | SSIM vùng mask |
|---|---:|---:|---:|---:|---:|
| Telea | 0.0072 | 28.108 | 17.777 | 0.949 | 0.519 |
| Navier-Stokes | 0.0071 | 27.956 | 17.624 | 0.948 | 0.511 |
| LaMa | 12.8040 | 29.715 | 19.383 | 0.956 | 0.587 |

Đây là kết quả minh họa trên bộ ảnh mẫu nhỏ và mask tổng hợp; không đủ để kết
luận tổng quát rằng một thuật toán luôn tốt hơn. Chi tiết có thể xem tại
`results/verified_demo_final/results.csv`,
`results/verified_demo_final/summary.csv` và
`results/verified_demo_final/experiment.json`.

#### Benchmark mở rộng trên Open Images

Để có phép so sánh lớn hơn, có thể tải một tập con 500 ảnh validation từ Open
Images. Script chỉ chọn ảnh có metadata giấy phép CC BY 2.0 và giữ tác giả,
tiêu đề, trang ảnh gốc cùng URL nguồn trong manifest:

```powershell
python scripts\download_open_images_subset.py --count 500 --seed 2026
python -m evaluation.benchmark `
  --dataset dataset\open_images_500\original `
  --manifest dataset\open_images_500\manifest.csv `
  --output results\open_images_500 `
  --max-dimension 256 --masks brush --device cpu
```

Lần chạy benchmark trên gồm 500 ảnh, một mask nét vẽ cố định theo seed và cả
ba phương pháp. LaMa dùng checkpoint pretrained; đây không phải huấn luyện
trọng số. Hãy ghi công tác giả theo manifest nếu sử dụng ảnh và tuân thủ điều
kiện CC BY 2.0 khi chia sẻ dữ liệu.

Kết quả chạy thực tế trên CPU, seed 2026, một mask brush/ảnh và giới hạn
256 px (500/500 ảnh thành công cho mỗi phương pháp):

| Phương pháp | Thời gian TB (s) | PSNR toàn ảnh (dB) | PSNR vùng mask (dB) | SSIM toàn ảnh | SSIM vùng mask |
|---|---:|---:|---:|---:|---:|
| Telea | 0.0087 | 29.484 | 19.274 | 0.951 | 0.585 |
| Navier-Stokes | 0.0092 | 29.520 | 19.310 | 0.952 | 0.590 |
| LaMa pretrained | 13.361 | 31.227 | 21.017 | 0.960 | 0.668 |

Một trường hợp LaMa hết thời gian chờ ở lượt đầu và chạy lại thành công; thời
gian tổng hợp dùng lượt chạy lại, chi tiết được lưu trong
`results/open_images_500/experiment.json`. Đây là benchmark ảnh phổ thông với
mask tổng hợp, không phải kết quả huấn luyện và không chứng minh chất lượng
tổng quát cho mọi loại ảnh/hư hỏng.

### Tóm tắt để báo cáo

- **Nguồn dữ liệu:** sáu ảnh mẫu từ các hàm `skimage.data` cụ thể, được ghi tên
  hàm và phiên bản thư viện trong manifest. Điều khoản gốc của từng ảnh vẫn cần
  được xác minh trước khi phân phối lại; tập này phù hợp để minh họa quy trình,
  không đại diện cho benchmark lớn.
- **Tiền xử lý thực nghiệm:** giải mã bằng Pillow, chuẩn hóa thành `uint8`, màu
  theo BGR cho OpenCV, tùy chọn thu nhỏ giữ tỉ lệ; sinh mask nhị phân có seed,
  tạo vùng khuyết bằng cách đặt pixel trong mask thành đen, dùng ảnh sạch làm
  tham chiếu.
- **Đóng góp triển khai:** tích hợp giao diện và ba phương pháp, xử lý ảnh/mask,
  xây dựng đánh giá và benchmark hàng loạt có thể lặp lại, xuất CSV và kiểm thử.
- **Huấn luyện:** LaMa được fine-tune thử nghiệm trên 2.500 ảnh Open Images
  (1.875 train / 625 validation), sau đó fine-tune tiếp với 150 ảnh tường
  Openverse (105 train / 22 validation / 23 test). Telea và Navier-Stokes là
  baseline OpenCV, không có bước train.
- **Slide thuyết trình đầy đủ:** tạo lại bằng
  `.\.venv-lama\Scripts\python.exe .\scripts\build_full_presentation.py`.
  Script tạo `Thuyet_trinh_Image_Inpainting_day_du.pptx` gồm 19 slide và ghi
  chú thuyết trình tiếng Việt; nội dung lấy từ manifest và kết quả thực nghiệm
  trong `dataset/` và `results/`.

## Tiến độ

- [x] Giai đoạn 1: kiến trúc, cấu trúc thư mục, phụ thuộc cơ bản, hướng dẫn môi
  trường.
- [x] Giai đoạn 2: tiền xử lý ảnh/mask và hai thuật toán OpenCV.
- [x] Giai đoạn 3: tích hợp và xác minh LaMa pretrained (inference CPU đã chạy).
- [x] Giai đoạn 4: giao diện Streamlit, vẽ mask, chạy thuật toán và tải kết quả.
- [x] Giai đoạn 5: PSNR/SSIM toàn ảnh và vùng mask, so sánh ba thuật toán, CSV.
- [x] Giai đoạn 6: smoke/integration tests và hoàn thiện hướng dẫn demo.
