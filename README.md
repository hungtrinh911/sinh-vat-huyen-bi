# Sinh vật huyền bí 🐉

Kho tư liệu và kịch bản dựng sẵn cho các kênh video về sinh vật huyền bí. Mỗi loài có hồ sơ đã kiểm chứng nguồn, kịch bản Shorts ~70 giây, kịch bản reel 30–45 giây, prompt ảnh/video AI, phụ đề và ảnh có giấy phép tự do.

| Kênh | Nội dung | Số loài |
|---|---|---|
| [World](World/README.md) | Cryptid phương Tây và thế giới, các nhánh rồng châu Âu (wyvern, wyrm, drake, amphiptere, lindworm) | 18 |
| [China](China/README.md) | Thần thú Trung Hoa, Sơn Hải Kinh, Long sinh cửu tử (chín con của rồng), cryptid hiện đại | 24 |
| [Vietnam](Vietnam/README.md) | Truyền thuyết và sinh vật huyền bí Việt Nam | 4 |

## Làm video bằng giao diện web

Thư mục [`studio/`](studio/README.md) là web app chạy trên máy: chọn loài, chọn giọng (VieNeu tiếng Việt, Kokoro tiếng Anh), chọn kịch bản có sẵn hoặc để DeepSeek viết mới, bấm **Tạo video** và theo dõi từng bước trực tiếp. Hướng dẫn cài trên Mac ở [studio/README.md](studio/README.md).

## Quy ước độ tin cậy

| Nhãn | Ý nghĩa |
|---|---|
| ✅ **Đã kiểm chứng** | Có bằng chứng khoa học, tài liệu lịch sử hoặc báo chí uy tín xác nhận |
| 📜 **Truyền thuyết** | Chuyện dân gian, thần thoại, văn học |
| ❓ **Chưa xác minh** | Lời khai nhân chứng, nguồn mâu thuẫn hoặc nguồn yếu |

Nguồn xếp 3 cấp: **(A)** bài học thuật, bảo tàng, đại học, thư viện, cơ quan nhà nước; **(B)** báo lớn, Wikipedia, Britannica; **(C)** blog, wiki cộng đồng, trang chuyên về cryptid. Mọi link đều được mở hoặc thấy trong kết quả tìm kiếm khi soạn; trước khi đăng video vẫn nên mở lại để kiểm tra.

## Cấu trúc một loài

```
<Kênh>/<loai>/
├── README.md                 hồ sơ: tên gọi, mô tả, truyền thuyết, mốc thời gian, khoa học, nguồn, ý tưởng video dài
├── images/                   ảnh từ Wikimedia Commons (public domain / CC0 / CC BY / CC BY-SA) + CREDITS.md
└── video/
    ├── storyboard.json       NGUỒN DỮ LIỆU CHÍNH: cảnh, lời thoại, prompt, thông tin YouTube, khối "reel"
    ├── kich-ban.md           kịch bản Shorts ~70s đọc được (sinh từ storyboard)
    ├── prompts.md            prompt ảnh + chuyển động từng cảnh, thumbnail
    ├── capcut-srt.srt        phụ đề theo cảnh
    ├── moneyprinter.json     tham số cho MoneyPrinterTurbo
    ├── reel.md               kịch bản reel 30–45s (chữ trên màn hình, lời thoại, prompt)
    ├── reel-srt.srt
    └── reel-moneyprinter.json
```

Mỗi kênh có `channel.json`: tên kênh gợi ý, phong cách hình (`visual_style`), negative prompt, giọng đọc, nhạc nền, intro/outro.

### Định dạng storyboard.json (cho web app đọc)

```jsonc
{
  "slug": "kraken", "title_vi": "...", "channel": "World",
  "creature_design": "mô tả ngoại hình cố định, tiếng Anh",
  "style_override": "tùy chọn, ghi đè visual_style của kênh",
  "image_search": ["từ khóa Wikimedia Commons"], "stock_terms": ["từ khóa footage"],
  "scenes": [{"id": 1, "section": "Hook", "duration_s": 8, "label": "📜", "source": "ai|archive|stock",
              "voiceover": "lời thoại tiếng Việt", "visual": "mô tả cảnh", "image_prompt": "...", "video_prompt": "..."}],
  "youtube": {"title": "...", "description": "...", "tags": [], "thumbnail": {"text": "...", "prompt": "..."}},
  "reel": {"music": "...", "caption": "...", "hashtags": [], "cta": "...",
           "shots": [{"duration_s": 3, "on_screen_text": "...", "voiceover": "...", "label": "", "image_prompt": "...", "video_prompt": "..."}]}
}
```

## Công cụ

```bash
python3 tools/render_video.py                 # sinh lại kich-ban.md, prompts.md, reel.md, SRT, JSON cho mọi loài
python3 tools/render_video.py China/ky-lan     # một loài
python3 tools/fetch_images.py                 # tải ảnh có giấy phép tự do từ Wikimedia Commons theo image_search
```

**Ảnh:** hiện mới có ảnh cho vài loài vì Wikimedia giới hạn tốc độ máy chủ dùng để soạn repo. Chạy `python3 tools/fetch_images.py` trên máy của bạn để tải đủ ảnh cho mọi loài (mất khoảng 15–30 phút, chạy lại nhiều lần được, ảnh đã có sẽ bỏ qua), rồi commit thư mục `images/`.

Sửa nội dung thì sửa `storyboard.json` rồi chạy `render_video.py`; không sửa tay các file sinh ra.

Quy trình từ nghiên cứu đến đăng video: xem [QUY-TRINH.md](QUY-TRINH.md). Thêm loài mới: copy `templates/sinh-vat-template.md` và một `storyboard.json` mẫu.
