# Hệ thống chuyển văn bản thành giọng nói (Việt – Anh – Trung)

Nhóm 11 – Môn Xử lý ngôn ngữ tự nhiên – Trường Đại học Giao thông Vận tải.

Ứng dụng web chạy cục bộ trên Windows: nhập văn bản, chọn ngôn ngữ, giọng nam/nữ, tốc độ đọc, nghe thử và tải MP3.
Mô hình sinh giọng: **OmniVoice** (k2-fsa, mô hình ngôn ngữ khuếch tán, 24 kHz). Phần xử lý ngôn ngữ của nhóm:
**module chuẩn hoá văn bản tiếng Việt** (`text_norm_vi.py`) đổi số, ngày, giờ, đơn vị, tiền tệ, số điện thoại,
số La Mã, viết tắt (kể cả viết tắt nhập nhằng theo ngữ cảnh)… sang dạng chữ đọc được trước khi đưa vào mô hình.

## 1. Chạy ứng dụng

Yêu cầu: Windows 10/11, Python 3.11, GPU NVIDIA (đã thử trên GTX 1650 4 GB) hoặc CPU (rất chậm).

| Bước | Việc làm |
|---|---|
| 1 | `setup.bat` – tạo `.venv`, cài PyTorch CUDA 12.6 và thư viện, kiểm tra GPU |
| 2 | Đặt audio mẫu vào `refs\` (`vi_female.wav` + `.txt`, `vi_male.wav` + `.txt`), chạy `prepare.bat` |
| 3 | `run.bat` – mở http://127.0.0.1:8000 |

Trên giao diện có ô **“Chuẩn hoá văn bản tiếng Việt”** (bật/tắt để so sánh) và nút **“Xem văn bản sau chuẩn hoá”**
hiển thị từng token: loại, chữ gốc, cách đọc. Sau mỗi lần sinh, trang hiển thị thời gian xử lý, độ dài âm thanh và RTF;
mọi yêu cầu được ghi vào `logs\requests.csv`.

## 2. Cấu trúc mã nguồn

```
app.py               FastAPI: /api/tts (MP3 + header thời gian), /api/normalize (xem token)
tts_engine.py        Bọc OmniVoice: chia đoạn, chọn giọng, đo thời gian/RTF (dùng chung cho app và script đánh giá)
text_norm_vi.py      Module chuẩn hoá tiếng Việt: tách token -> phân loại -> đọc thành chữ
device.py            Chọn GPU/CPU, FP16/FP32 theo compute capability
prepare_voices.py    Tạo voices\*.pt (giọng nhân bản) từ refs\
static\index.html    Giao diện
eval\                Toàn bộ phần đánh giá (mục 3)
```

Pipeline chuẩn hoá: quét văn bản, tại mỗi vị trí thử các luật theo thứ tự ưu tiên
(số điện thoại → ngày đầy đủ → tháng/năm → ngày/tháng → giờ → khoảng số/tỉ số → tiền tệ → phần trăm → đơn vị đo →
số La Mã → số thứ tự → số âm → viết tắt cố định → viết tắt nhập nhằng → số thập phân → số nguyên).
Viết tắt nhập nhằng (ĐT, CN, HS, TP, GD, TT, QĐ, KT, CT, HN, BS) được chọn nghĩa bằng cách đếm từ khoá trong cửa sổ
±6 từ xung quanh; không có từ khoá nào thì lấy nghĩa phổ biến nhất.

## 3. Đánh giá (để điền vào báo cáo)

Cài thêm thư viện: `setup_eval.bat` (PhoWhisper qua `transformers`, `librosa`, `matplotlib`).

| File .bat | Đo gì | Kết quả trong `eval\results\` |
|---|---|---|
| `eval_1_chuan_hoa.bat` | Độ chính xác chuẩn hoá trên 217 câu có đáp án, theo 14 loại token; so với không chuẩn hoá và bản v1 (bảng tra) | `normalization_table.md`, `normalization_errors_v2.txt` |
| `eval_2_giong_noi.bat` | (a) Sinh 42 câu có/không chuẩn hoá; (b) PhoWhisper nhận dạng lại → CER/WER; (c) thời gian & RTF theo độ dài 50–800 ký tự | `intelligibility_table.md`, `speed_table.md`, `speed_chart.png` |
| `setup_vieneu.bat` → `run_vieneu.bat` | Baseline VieNeu-TTS (môi trường riêng `.venv-vieneu`, chạy CPU) sinh cùng 42 câu; chạy lại `eval\eval_intelligibility.py` để có CER/WER của VieNeu | `synth_vieneu.csv`, bảng CER cập nhật |
| `eval_3_tao_phieu_mos.bat` | Tạo phiếu chấm MOS ẩn danh: 20 câu × 3 hệ thống (OmniVoice có / không chuẩn hoá, VieNeu), thứ tự xáo trộn riêng cho mỗi người chấm | `eval\mos\mos_cham_diem.html` (gửi người chấm), `eval\mos\key.csv` (giữ kín) |
| `eval_4_tinh_mos.bat` | MOS ± khoảng tin cậy 95% từng hệ thống, MOS theo từng người chấm | `mos_table.md` |

Các tham số hay dùng:

```
.venv\Scripts\python eval\eval_intelligibility.py --asr vinai/PhoWhisper-base    # nếu PhoWhisper-small thiếu VRAM
.venv\Scripts\python eval\eval_intelligibility.py --no-hyp-norm                  # so sánh khắt khe (xem 3.2)
.venv\Scripts\python eval\eval_speed.py --repeats 5 --lengths 50,100,200,400
.venv\Scripts\python eval\eval_normalization.py --testset eval\norm_testset_heldout.tsv
```

Có thể đặt biến môi trường `OMNI_NUM_STEP` (vd `set OMNI_NUM_STEP=16`) để đổi số bước khuếch tán và đo lại tốc độ/chất lượng.

### 3.1. Kết quả chuẩn hoá hiện có (217 câu, độ chính xác cả câu)

| Hệ thống | Đúng cả câu | CER |
|---|---|---|
| Không chuẩn hoá | 0,0% | – |
| v1 – bảng tra viết tắt (bản nộp lần 1) | 52,1% | – |
| v2 – pipeline tách token + phân loại | **96,8%** | 1,2% |

7 câu v2 còn sai (giữ nguyên, ghi là hạn chế): số tổng đài / mã OTP / số khẩn cấp viết liền không có dấu hiệu
(1900 6789, 482913, 113, 0283 8123 456) bị đọc như số lượng; phân số chỉ điểm/bài (“17/20 điểm”) đọc “phần” thay vì “trên”;
“ĐT Việt Nam vào chung kết” thiếu từ khoá thể thao nên chọn nghĩa “điện thoại”.

### 3.2. Lưu ý trung thực khi viết báo cáo

- Bộ 217 câu do nhóm tự viết **cùng lúc** với luật, nên kết quả lạc quan. Trong quá trình làm, 2 lỗi ưu tiên luật
  được sửa sau khi xem kết quả test (GD&ĐT bị tách đôi; viết tắt đứng trước dấu chấm cuối câu). Nên bổ sung
  **bộ test độc lập**: một thành viên khác lấy ~50 câu thật từ báo điện tử (chưa ai xem luật), điền vào
  `eval\norm_testset_heldout.tsv` (cột `id, loai, dau_vao, dap_an`; `dap_an` viết tay cách đọc đúng), rồi chạy
  `eval_normalization.py --testset eval\norm_testset_heldout.tsv` và báo cáo **cả hai** con số.
- CER/WER qua ASR: đáp án là cách đọc chuẩn (cột `dap_an`). PhoWhisper đôi khi tự viết “5%” thay vì “năm phần trăm”,
  nên mặc định kết quả ASR được đổi chữ số sang chữ bằng cùng module trước khi so; tuỳ chọn `--no-hyp-norm` tắt bước này.
  Nên báo cáo cả hai và nói rõ quy ước. CER còn gồm cả lỗi của ASR, nên chỉ có ý nghĩa **so sánh giữa các hệ thống**.
- MOS: cần khoảng 10 người chấm trở lên, nghe bằng tai nghe; ghi rõ số người, số câu, thang điểm, cách ẩn danh.
- Tốc độ: ghi rõ GPU, FP16/FP32, num_step, có chạy nháp (warm-up) và lấy trung bình 3 lần; dùng số đo này thay cho
  các con số bấm giờ tay trước đây.

## 4. Giấy phép và đạo đức

OmniVoice và VieNeu-TTS dùng theo giấy phép của tác giả. Chỉ nhân bản giọng của người đã đồng ý cho dùng giọng mình.
