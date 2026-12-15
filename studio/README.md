# Sinh Vật Studio

Web app chạy trên máy để làm video dọc 9:16 về sinh vật huyền bí: **chọn loài, chọn giọng, chọn kịch bản, bấm Tạo video**, rồi ngồi xem từng bước chạy trực tiếp.

```
Kịch bản (có sẵn trong repo / DeepSeek V4.1 Flash viết mới)
   → Lồng tiếng (VieNeu-TTS v3 Turbo tiếng Việt · Kokoro-82M tiếng Anh, đều offline)
   → Vẽ tranh từng cảnh (OpenRouter FLUX.2 Klein, hoặc vẽ offline bằng mflux)
   → Dựng: chuyển động camera, mờ chéo, sương/hạt phim/bụi bay, phụ đề chữ to, nhạc nền
   → video .mp4 + phụ đề .srt + mô tả YouTube
```

## Cài đặt (MacBook M1, làm một lần)

Cần [Homebrew](https://brew.sh). Mở Terminal:

```bash
git clone https://github.com/hungtrinh911/sinh-vat-huyen-bi.git
cd sinh-vat-huyen-bi/studio
./setup-mac.sh
```

Script cài ffmpeg, uv, môi trường Python cho app, VieNeu-TTS và mlx-audio (Kokoro) vào `~/sinh-vat-tts`.

Sau đó mở `studio/.env` và điền key OpenRouter (lấy ở openrouter.ai/keys):

```
OPENROUTER_API_KEY=sk-or-...
```

## Mỗi lần dùng

```bash
cd sinh-vat-huyen-bi/studio
./start-tts.sh     # mở 2 server giọng đọc chạy nền (lần đầu tải model, chờ 1-2 phút)
./run.sh           # mở web app ở http://127.0.0.1:7860
```

Góc trên bên phải có các chấm trạng thái: OpenRouter key, VieNeu, Kokoro, ffmpeg. Chấm đỏ nghĩa là phần đó chưa chạy. Tắt server giọng đọc: `./start-tts.sh stop`.

## Dùng giao diện

1. **Chọn loài**: nhãn "bản dài" / "reel" cho biết loài đó đã có kịch bản sẵn trong repo.
2. **Giọng đọc**: VieNeu (25 giọng Việt, 3 miền) hoặc Kokoro (tiếng Anh). Bấm "Nghe thử". Chọn giọng tiếng Anh thì kịch bản tự được dịch sang tiếng Anh. Có thể thêm **giọng clone** từ đoạn ghi âm 3-8 giây (chỉ dùng giọng của mình hoặc người đã đồng ý).
3. **Kịch bản**: "Có sẵn · bản dài" (~60-75s), "Có sẵn · reel" (30-45s), hoặc "AI viết mới" từ hồ sơ `README.md` của loài. Có thể sửa lời thoại từng cảnh ngay trên giao diện trước khi tạo.
4. **Hình ảnh và nhạc**: chọn phong cách vẽ, nguồn vẽ, nhạc nền (bỏ file .mp3 vào `studio/music/`).
5. Bấm **Tạo video**. Cột bên phải hiện từng bước, ảnh từng cảnh hiện dần ra, thanh tiến độ dựng video và nhật ký. Xong thì xem và tải ngay trên trang.

Video và mọi file trung gian nằm trong `studio/output/<mã-job>/`. Ảnh được cache: tạo lại cùng loài, cùng phong cách không mất tiền vẽ lại.

## Phong cách hình: làm được gì, không làm được gì

- **Làm được**: mỗi cảnh là **một bức tranh minh họa đầy đủ** (không phải sticker dán lên nền), vẽ theo phong cách chọn trong `styles.json`. Kiểu mặc định "Tranh minh họa board game" mô phỏng *phong cách chung* của tranh board game kiểu Leder Games (mảng màu phẳng, chất gouache, hình khối đậm, bảng màu trầm), không ghi tên họa sĩ và không chép tác phẩm cụ thể. Ảnh được làm sống bằng chuyển động camera (đẩy vào, kéo ra, lia, ngước), mờ chéo giữa cảnh, sương, hạt phim, bụi bay.
- **Không làm được (bản này)**: nhân vật cử động chân tay, miệng như phim hoạt hình. Muốn vậy cần AI tạo video từ ảnh (Kling, Veo, Seedance...), giá khoảng 0,3-1 USD cho mỗi đoạn 5 giây; có thể thêm sau.
- Thêm phong cách mới: thêm một mục vào `studio/styles.json` (id, tên, mô tả, prompt, negative).

## Chi phí ước tính (giá OpenRouter 12/2026, kiểm tra lại trên openrouter.ai)

| Phần | Giá | 1 video 6-8 cảnh |
|---|---|---|
| Kịch bản DeepSeek V4.1 Flash | $0.05 / $0.48 mỗi 1M token vào/ra | dưới 0.5 cent |
| Ảnh FLUX.2 Klein 4B (mặc định) | ~$0.014 / ảnh | ~10-13 cent (cả ảnh mẫu sinh vật) |
| Ảnh GPT Image 2 | ~$0.006-0.014 / ảnh | ~5-12 cent |
| Ảnh Gemini 3.1 Flash Image | ~$0.067 / ảnh | ~50-60 cent |
| Giọng đọc VieNeu, Kokoro | miễn phí, chạy trên máy | 0 |
| Vẽ offline mflux | miễn phí | 0 (nhưng vài phút mỗi ảnh trên M1 16GB) |

Đổi model ảnh bằng `IMAGE_MODEL` trong `.env`.

## Vẽ offline (tùy chọn)

```bash
uv tool install mflux
```

Rồi chọn nguồn vẽ "Vẽ offline trên Mac". App gọi `mflux-generate-flux2 --model flux2-klein-4b`. Lần đầu tải model khoảng 16 GB. Trên M1 16GB mỗi ảnh mất vài phút; nếu thiếu RAM, thêm `--quantize 4` vào `MFLUX_EXTRA` trong `.env`.

## Thêm kịch bản cho loài mới

App đọc `<Kênh>/<loài>/video/storyboard.json` (xem các loài trong `World/`, `China/`): `scenes[]` cho bản dài, `reel.shots[]` cho reel, mỗi cảnh có `voiceover`, `image_prompt`, `section`, `label`, `on_screen_text`. Loài chỉ có `README.md` thì vẫn chọn được, dùng "AI viết mới".

## Chạy thử không tốn tiền

Chọn giọng "Không lồng tiếng" và nguồn vẽ "Ảnh giả" để thử toàn bộ luồng dựng video mà không cần key hay server giọng đọc.

## Gỡ lỗi

- **Chấm VieNeu đỏ**: xem `studio/cache/vieneu.log`. Lần đầu server tải model nên mất 1-2 phút.
- **Chấm Kokoro đỏ**: xem `studio/cache/kokoro.log`. Nếu báo thiếu gói, chạy `~/sinh-vat-tts/mlx/bin/python -m pip install "misaki[en]"`.
- **Xuất video chậm**: đặt `VIDEO_CODEC=h264_videotoolbox` trong `.env` để dùng chip mã hóa của Mac.
- Lỗi chi tiết của từng job nằm ở `studio/output/<mã-job>/error.log`.
