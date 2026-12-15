# Sinh vật huyền bí 🐉

Kho tư liệu về các sinh vật huyền bí (cryptid) và sinh vật trong truyền thuyết, dùng làm nền cho loạt video.
Mỗi sinh vật có một hồ sơ riêng gồm nguồn gốc, mô tả, truyền thuyết, các lần nhìn thấy, giải thích khoa học, nguồn tham khảo và ý tưởng kịch bản.

## Làm video bằng giao diện web

Thư mục [`studio/`](studio/README.md) là web app chạy trên máy: chọn loài, chọn giọng (VieNeu tiếng Việt, Kokoro tiếng Anh), chọn kịch bản có sẵn hoặc để DeepSeek viết mới, bấm **Tạo video** và theo dõi từng bước trực tiếp. Hướng dẫn cài trên Mac ở [studio/README.md](studio/README.md).

## Quy ước độ tin cậy

Mỗi thông tin trong hồ sơ được gắn nhãn để không lẫn truyền thuyết với sự thật:

| Nhãn | Ý nghĩa |
|---|---|
| ✅ **Đã kiểm chứng** | Có bằng chứng khoa học, tài liệu lịch sử hoặc báo chí uy tín xác nhận |
| 📜 **Truyền thuyết** | Chuyện dân gian, thần thoại, lời kể truyền miệng |
| ❓ **Chưa xác minh** | Lời khai nhân chứng, ảnh/video gây tranh cãi, nguồn yếu |

Nguồn được xếp theo 3 cấp: **(A)** bài báo khoa học, bảo tàng, đại học, cơ quan nhà nước; **(B)** báo chí lớn, Wikipedia (dùng làm điểm khởi đầu); **(C)** blog, wiki cộng đồng, trang về cryptid (chỉ dùng để lấy lời kể, không dùng để khẳng định sự thật).

## Danh sách sinh vật

### Việt Nam
| Sinh vật | Loại | Trạng thái thực tế |
|---|---|---|
| [Người rừng (Batutut)](sinh-vat/viet-nam/nguoi-rung.md) | Cryptid | Chưa có bằng chứng |
| [Thuồng luồng](sinh-vat/viet-nam/thuong-luong.md) | Thần thoại | Có thể bắt nguồn từ cá sấu, trăn, rắn nước |
| [Rùa thần Hồ Gươm (Kim Quy)](sinh-vat/viet-nam/rua-ho-guom.md) | Truyền thuyết + loài có thật | Loài *Rafetus swinhoei* có thật, gần tuyệt chủng |
| [Ma lai](sinh-vat/viet-nam/ma-lai.md) | Tín ngưỡng dân gian | Không có thật; từng gây ra án mạng do mê tín |

### Thế giới
| Sinh vật | Khu vực | Trạng thái thực tế |
|---|---|---|
| [Bigfoot (Sasquatch)](sinh-vat/the-gioi/bigfoot.md) | Bắc Mỹ | Chưa có bằng chứng; nhiều vụ giả mạo |
| [Yeti (Người tuyết)](sinh-vat/the-gioi/yeti.md) | Himalaya | Mẫu DNA phần lớn là gấu |
| [Quái vật hồ Loch Ness (Nessie)](sinh-vat/the-gioi/quai-vat-loch-ness.md) | Scotland | eDNA không thấy bò sát; nhiều DNA lươn |
| [Chupacabra](sinh-vat/the-gioi/chupacabra.md) | Puerto Rico, châu Mỹ | Chó sói đồng bị ghẻ; nguồn gốc liên quan phim *Species* |
| [Mothman (Người bướm)](sinh-vat/the-gioi/mothman.md) | West Virginia, Mỹ | Có thể là cú hoặc sếu |
| [Kraken](sinh-vat/the-gioi/kraken.md) | Bắc Âu | Mực khổng lồ có thật, quay được năm 2012 |
| [Jersey Devil](sinh-vat/the-gioi/jersey-devil.md) | New Jersey, Mỹ | Truyền thuyết; có thể từ châm biếm chính trị |
| [Mokele-mbembe](sinh-vat/the-gioi/mokele-mbembe.md) | Congo | Không có bằng chứng |

## Cấu trúc thư mục

```
README.md                 ← file này
QUY-TRINH.md              ← quy trình từ nghiên cứu đến làm video
templates/                ← mẫu hồ sơ để thêm sinh vật mới
sinh-vat/viet-nam/        ← hồ sơ sinh vật Việt Nam
sinh-vat/the-gioi/        ← hồ sơ sinh vật thế giới
video/ke-hoach-video.md   ← kế hoạch các tập video, trạng thái sản xuất
```

## Thêm sinh vật mới

1. Copy `templates/sinh-vat-template.md` vào thư mục phù hợp, đặt tên file không dấu, nối bằng gạch ngang.
2. Điền đủ các mục, gắn nhãn ✅ 📜 ❓ cho từng ý quan trọng.
3. Mỗi khẳng định "đã kiểm chứng" phải có ít nhất một nguồn cấp A hoặc B.
4. Thêm dòng vào bảng ở trên và vào `video/ke-hoach-video.md`.

> Lưu ý: nội dung được tổng hợp đến tháng 12/2026. Trước khi làm video, hãy mở lại các link nguồn để kiểm tra thông tin mới.
