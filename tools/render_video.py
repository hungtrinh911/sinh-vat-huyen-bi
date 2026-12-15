#!/usr/bin/env python3
"""Sinh tài liệu dựng video từ <loai>/video/storyboard.json.

Tạo ra trong cùng thư mục video/:
  - kich-ban.md        lời thoại theo cảnh, thời lượng, nhãn độ tin cậy
  - prompts.md         prompt ảnh (Midjourney/Flux/SDXL...), prompt video (Kling/Runway/Veo...), thumbnail
  - moneyprinter.json  tham số cho MoneyPrinterTurbo (kịch bản + từ khóa tìm footage)
  - capcut-srt.srt     phụ đề thô theo thời lượng cảnh, nhập vào CapCut/DaVinci
  - reel.md, reel-moneyprinter.json, reel-srt.srt   nếu storyboard có khối "reel" (Reels/TikTok 30–45s)

Cách dùng:
    python3 tools/render_video.py                 # tất cả
    python3 tools/render_video.py World/kraken    # một sinh vật
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def channel_style(channel):
    path = ROOT / channel / "channel.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def ts(sec):
    h, rem = divmod(int(sec), 3600)
    m, s = divmod(rem, 60)
    return f"{h:02}:{m:02}:{s:02},000"


def render(folder):
    sb = json.loads((folder / "video" / "storyboard.json").read_text(encoding="utf-8"))
    ch = channel_style(sb["channel"])
    style = sb.get("style_override") or ch.get("visual_style", "")
    neg = ch.get("negative_prompt", "")
    scenes = sb["scenes"]
    total = sum(s["duration_s"] for s in scenes)
    out = folder / "video"

    # kich-ban.md
    k = [f"# Kịch bản: {sb['title_vi']}", "",
         f"**Kênh:** {sb['channel']} · **Định dạng:** {sb.get('format', 'Shorts 9:16')} · **Tổng thời lượng:** ~{total}s",
         f"**Tiêu đề YouTube:** {sb['youtube']['title']}", "",
         "> Nhãn: ✅ đã kiểm chứng · 📜 truyền thuyết · ❓ chưa xác minh. Khi đọc, giữ đúng cách nói \"theo truyền thuyết\", \"nhân chứng kể\".", ""]
    t = 0
    for s in scenes:
        k += [f"## Cảnh {s['id']} — {s['section']} ({ts(t)[3:8]}–{ts(t + s['duration_s'])[3:8]}) {s.get('label', '')}", "",
              f"**Lời thoại:** {s['voiceover']}", "",
              f"**Hình ảnh:** {s['visual']}", f"**Nguồn hình:** {s.get('source', 'ai')}", ""]
        t += s["duration_s"]
    k += ["## Mô tả video (dán lên YouTube)", "", sb["youtube"].get("description", ""), "",
          "Nguồn tham khảo: xem README.md của sinh vật này. Nguồn ảnh: xem images/CREDITS.md.", "",
          "**Tags:** " + ", ".join(sb["youtube"].get("tags", []))]
    (out / "kich-ban.md").write_text("\n".join(k) + "\n", encoding="utf-8")

    # prompts.md
    p = [f"# Prompt dựng hình: {sb['title_vi']}", "",
         "Prompt viết bằng tiếng Anh vì hầu hết công cụ AI hiểu tốt hơn. Ghép **phong cách kênh** vào cuối mỗi prompt ảnh.", "",
         f"**Phong cách kênh:** `{style}`", "", f"**Negative prompt:** `{neg}`", "",
         f"**Thiết kế sinh vật (giữ nhất quán mọi cảnh):** `{sb['creature_design']}`", ""]
    for s in scenes:
        p += [f"## Cảnh {s['id']} — {s['section']}", "",
              "Ảnh (text-to-image, 9:16):", "```", f"{s['image_prompt']}, {style}", "```",
              "Chuyển động (image-to-video, 5s):", "```", s["video_prompt"], "```", ""]
    th = sb["youtube"]["thumbnail"]
    p += ["## Thumbnail (16:9)", "", f"Chữ trên ảnh: **{th['text']}**", "```", f"{th['prompt']}, {style}", "```"]
    (out / "prompts.md").write_text("\n".join(p) + "\n", encoding="utf-8")

    # moneyprinter.json
    mp = {
        "video_subject": sb["title_vi"],
        "video_script": " ".join(s["voiceover"] for s in scenes),
        "video_terms": sb.get("stock_terms", []),
        "video_aspect": "9:16",
        "video_language": "vi-VN",
        "voice_name": ch.get("voice_name", "vi-VN-NamMinhNeural-Male"),
        "subtitle_enabled": True,
        "_ghi_chu": "Tham số cho MoneyPrinterTurbo (POST /api/v1/videos). Kiểm tra lại tên trường với phiên bản đang dùng.",
    }
    (out / "moneyprinter.json").write_text(json.dumps(mp, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # srt
    srt, t = [], 0
    for i, s in enumerate(scenes, 1):
        srt += [str(i), f"{ts(t)} --> {ts(t + s['duration_s'])}", s["voiceover"], ""]
        t += s["duration_s"]
    (out / "capcut-srt.srt").write_text("\n".join(srt), encoding="utf-8")
    if "reel" in sb:
        render_reel(sb, ch, style, out)
    print(f"{folder.relative_to(ROOT)}: {len(scenes)} cảnh, {total}s" + (" + reel" if "reel" in sb else ""))


def render_reel(sb, ch, style, out):
    reel = sb["reel"]
    shots = reel["shots"]
    total = sum(s["duration_s"] for s in shots)
    r = [f"# Reel: {sb['title_vi']}", "",
         f"**Định dạng:** Reels / TikTok / Shorts 9:16 · **Thời lượng:** ~{total}s · **Nhạc:** {reel.get('music', ch.get('nhac_nen', ''))}",
         f"**Caption:** {reel.get('caption', '')}", f"**Hashtag:** {' '.join(reel.get('hashtags', []))}", "",
         "> 2 giây đầu quyết định người xem có lướt qua hay không: chữ to, hình gây sốc, câu hỏi.", "",
         "| # | Thời gian | Chữ trên màn hình | Lời thoại | Nhãn |", "|---|---|---|---|---|"]
    t = 0
    for i, s in enumerate(shots, 1):
        r.append(f"| {i} | {t}–{t + s['duration_s']}s | **{s.get('on_screen_text', '')}** | {s['voiceover']} | {s.get('label', '')} |")
        t += s["duration_s"]
    r += ["", "## Prompt từng shot", ""]
    for i, s in enumerate(shots, 1):
        r += [f"### Shot {i}", "Ảnh:", "```", f"{s['image_prompt']}, {style}, vertical 9:16", "```",
              "Chuyển động:", "```", s["video_prompt"], "```", ""]
    if reel.get("cta"):
        r += ["## Kêu gọi cuối reel", "", reel["cta"]]
    (out / "reel.md").write_text("\n".join(r) + "\n", encoding="utf-8")
    mp = {"video_subject": sb["title_vi"], "video_script": " ".join(s["voiceover"] for s in shots),
          "video_terms": sb.get("stock_terms", []), "video_aspect": "9:16", "video_language": "vi-VN",
          "voice_name": ch.get("voice_name", "vi-VN-NamMinhNeural-Male"), "subtitle_enabled": True}
    (out / "reel-moneyprinter.json").write_text(json.dumps(mp, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    srt, t = [], 0
    for i, s in enumerate(shots, 1):
        srt += [str(i), f"{ts(t)} --> {ts(t + s['duration_s'])}", s["voiceover"], ""]
        t += s["duration_s"]
    (out / "reel-srt.srt").write_text("\n".join(srt), encoding="utf-8")


def main():
    folders = [ROOT / f for f in sys.argv[1:]] or sorted(p.parent.parent for p in ROOT.glob("*/*/video/storyboard.json"))
    for f in folders:
        render(f)


if __name__ == "__main__":
    main()
