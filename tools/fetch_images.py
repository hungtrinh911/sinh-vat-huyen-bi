#!/usr/bin/env python3
"""Tải ảnh có giấy phép tự do từ Wikimedia Commons cho từng sinh vật.

Đọc trường "image_search" trong <loai>/video/storyboard.json (danh sách từ khóa
tìm kiếm hoặc tên file chính xác dạng "File:Ten_anh.jpg"), chỉ giữ ảnh public
domain / CC0 / CC BY / CC BY-SA, tải bản rộng 1280px vào <loai>/images/ và ghi
thông tin tác giả, giấy phép vào images/CREDITS.md + images/credits.json.

Cách dùng:
    python3 tools/fetch_images.py                 # tất cả sinh vật
    python3 tools/fetch_images.py China/ky-lan    # một sinh vật
    python3 tools/fetch_images.py --per-query 2 --max 6
"""
import argparse
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://commons.wikimedia.org/w/api.php"
UA = "sinh-vat-huyen-bi-research/1.0 (educational video research)"
ROOT = Path(__file__).resolve().parent.parent
ALLOWED = re.compile(r"^(public domain|pd|cc0|cc by(-sa)? ?[0-9.]*|cc-by(-sa)?-[0-9.]+)", re.I)
BLOCKED = re.compile(r"(nc|nd|fair use|non-free)", re.I)


def api(params):
    params = {**params, "format": "json", "formatversion": "2"}
    req = urllib.request.Request(API + "?" + urllib.parse.urlencode(params), headers={"User-Agent": UA})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except Exception:
            time.sleep(5 * (attempt + 1))
    raise RuntimeError("Commons API không phản hồi")


def strip_html(s):
    return re.sub(r"<[^>]+>", "", s or "").strip()


def candidates(query, limit):
    common = {"action": "query", "prop": "imageinfo", "iiprop": "url|extmetadata|mime", "iiurlwidth": "1280"}
    if query.startswith("File:"):
        data = api({**common, "titles": query})
    else:
        data = api({**common, "generator": "search", "gsrsearch": query, "gsrnamespace": "6", "gsrlimit": str(limit * 4)})
    pages = sorted(data.get("query", {}).get("pages", []), key=lambda p: p.get("index", 0))
    out = []
    for p in pages:
        ii = (p.get("imageinfo") or [{}])[0]
        if ii.get("mime") not in ("image/jpeg", "image/png"):
            continue
        meta = ii.get("extmetadata", {})
        lic = strip_html(meta.get("LicenseShortName", {}).get("value"))
        if not lic or BLOCKED.search(lic) or not ALLOWED.search(lic):
            continue
        out.append({
            "title": p["title"],
            "url": ii.get("thumburl") or ii.get("url"),
            "orig": ii.get("url"),
            "page": ii.get("descriptionurl"),
            "license": lic,
            "license_url": meta.get("LicenseUrl", {}).get("value", ""),
            "artist": strip_html(meta.get("Artist", {}).get("value")) or "Không rõ",
            "query": query,
        })
    return out


def safe_name(title):
    name = title.split(":", 1)[1]
    stem, _, ext = name.rpartition(".")
    stem = re.sub(r"[^A-Za-z0-9_-]+", "_", stem)[:60].strip("_")
    return f"{stem}.{ext.lower() if ext.lower() in ('jpg', 'jpeg', 'png') else 'jpg'}"


def process(folder, per_query, max_total):
    sb_path = folder / "video" / "storyboard.json"
    if not sb_path.exists():
        return
    sb = json.loads(sb_path.read_text(encoding="utf-8"))
    img_dir = folder / "images"
    img_dir.mkdir(exist_ok=True)
    cred_path = img_dir / "credits.json"
    credits = json.loads(cred_path.read_text(encoding="utf-8")) if cred_path.exists() else []
    have = {c["title"] for c in credits}
    for q in sb.get("image_search", []):
        got = 0
        for c in candidates(q, per_query):
            if len(credits) >= max_total or got >= per_query:
                break
            if c["title"] in have:
                continue
            fname = safe_name(c["title"])
            data = None
            c.pop("orig", None)
            for attempt in range(3):  # chỉ tải ảnh thu nhỏ: Wikimedia chặn tải ảnh gốc hàng loạt (HTTP 429)
                try:
                    with urllib.request.urlopen(urllib.request.Request(c["url"], headers={"User-Agent": UA}), timeout=60) as r:
                        data = r.read()
                    break
                except Exception as e:
                    print(f"  ! {c['title']}: {e}")
                    time.sleep(10 * (attempt + 1))
            if not data:
                continue
            (img_dir / fname).write_bytes(data)
            c["file"] = fname
            credits.append(c)
            have.add(c["title"])
            got += 1
            time.sleep(3)
    cred_path.write_text(json.dumps(credits, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [f"# Nguồn ảnh: {sb.get('title_vi', folder.name)}", "",
             "Ảnh tải từ Wikimedia Commons, chỉ giữ giấy phép public domain / CC0 / CC BY / CC BY-SA.",
             "Khi dùng trong video: ghi tác giả + giấy phép ở mô tả video. Ảnh CC BY-SA: bản chỉnh sửa phải giữ cùng giấy phép.",
             "Luôn mở trang gốc để kiểm tra lại giấy phép trước khi đăng.", "",
             "| File | Tác giả | Giấy phép | Trang gốc |", "|---|---|---|---|"]
    for c in credits:
        artist = c["artist"].replace("|", "/").replace("\n", " ")[:80]
        lines.append(f"| [{c['file']}]({c['file']}) | {artist} | {c['license']} | [Commons]({c['page']}) |")
    (img_dir / "CREDITS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{folder.relative_to(ROOT)}: {len(credits)} ảnh")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folders", nargs="*")
    ap.add_argument("--per-query", type=int, default=2)
    ap.add_argument("--max", type=int, default=6)
    a = ap.parse_args()
    folders = [ROOT / f for f in a.folders] or sorted(p.parent.parent for p in ROOT.glob("*/*/video/storyboard.json"))
    for f in folders:
        try:
            process(f, a.per_query, a.max)
        except Exception as e:
            print(f"{f.relative_to(ROOT)}: lỗi {e}, chạy lại sau")
        time.sleep(2)


if __name__ == "__main__":
    sys.exit(main())
