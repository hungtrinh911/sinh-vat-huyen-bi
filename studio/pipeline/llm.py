"""Gọi DeepSeek V4.1 Flash qua OpenRouter để viết hoặc dịch kịch bản."""
import json
import re

import httpx

from . import config

WRITER_RULES = """Bạn là biên kịch cho kênh video ngắn về sinh vật huyền bí. Viết lời dẫn tiếng {lang_name}.
Quy tắc:
- Câu ngắn, dễ đọc thành tiếng, giọng kể chuyện cuốn hút. Không dùng emoji, không dùng ký hiệu đặc biệt trong lời thoại.
- Cảnh đầu là hook mạnh trong 1-2 câu. Cảnh cuối là câu hỏi mở mời người xem bình luận.
- Trung thực: phân biệt rõ "theo truyền thuyết", "nhân chứng kể", "nghiên cứu cho thấy". Chỉ dùng sự kiện có trong hồ sơ, không bịa số liệu, ngày tháng, tên người.
- Gắn nhãn mỗi cảnh: "✅" (đã kiểm chứng), "📜" (truyền thuyết), "❓" (chưa xác minh) hoặc "" nếu là câu kết.
- {length_rule}
- image_prompt viết bằng tiếng Anh, chỉ tả nội dung khung hình (chủ thể, hành động, bối cảnh, ánh sáng, góc máy), KHÔNG ghi phong cách vẽ, KHÔNG có chữ trong ảnh, KHÔNG nêu tên họa sĩ. Khi sinh vật xuất hiện, tả nó khớp với creature_design.
- creature_design: một câu tiếng Anh tả ngoại hình cố định của sinh vật để mọi cảnh vẽ nhất quán.
- on_screen_text: 2-5 chữ IN HOA ngắn gọn để hiện trên màn hình (tiếng {lang_name}).

Chỉ trả về JSON đúng dạng:
{{"title": "...", "creature_design": "...", "scenes": [{{"section": "...", "label": "✅", "voiceover": "...", "on_screen_text": "...", "image_prompt": "..."}}]}}"""

LENGTH = {
    "full": "Bản dài khoảng 60-75 giây: 6-8 cảnh, mỗi cảnh 25-40 từ lời thoại.",
    "reel": "Bản reel 30-45 giây: 5-6 cảnh, mỗi cảnh 10-25 từ lời thoại, nhịp nhanh.",
}


class LLMError(RuntimeError):
    pass


def chat(messages, json_mode=True, temperature=0.8, timeout=180):
    if not config.OPENROUTER_KEY:
        raise LLMError("Chưa có OPENROUTER_API_KEY trong studio/.env")
    body = {"model": config.SCRIPT_MODEL, "messages": messages, "temperature": temperature}
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    r = httpx.post(f"{config.OPENROUTER_BASE}/chat/completions", json=body, timeout=timeout,
                   headers={"Authorization": f"Bearer {config.OPENROUTER_KEY}",
                            "X-Title": "Sinh Vat Studio"})
    if r.status_code >= 400:
        raise LLMError(f"OpenRouter lỗi {r.status_code}: {r.text[:300]}")
    content = r.json()["choices"][0]["message"].get("content") or ""
    return parse_json(content) if json_mode else content


def parse_json(text):
    text = text.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1)
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < 0:
        raise LLMError("AI không trả về JSON")
    return json.loads(text[start:end + 1])


def _clean(data, kind, lang):
    scenes = []
    for i, s in enumerate(data.get("scenes") or [], 1):
        vo = (s.get("voiceover") or "").strip()
        if not vo:
            continue
        scenes.append({"id": i, "section": s.get("section") or f"Cảnh {i}", "label": s.get("label", ""),
                       "voiceover": vo, "on_screen_text": s.get("on_screen_text", ""),
                       "image_prompt": s.get("image_prompt", "")})
    if len(scenes) < 2:
        raise LLMError("AI trả về kịch bản quá ngắn, thử lại")
    return {"title": data.get("title", ""), "creature_design": data.get("creature_design", ""),
            "lang": lang, "kind": kind, "source": "ai", "scenes": scenes}


def write_script(profile_md, channel, kind="full", lang="vi", note="", creature_design=""):
    lang_name = "Việt" if lang == "vi" else "Anh"
    system = WRITER_RULES.format(lang_name=lang_name, length_rule=LENGTH.get(kind, LENGTH["full"]))
    user = f"Kênh: {channel}\n"
    if creature_design:
        user += f"creature_design gợi ý: {creature_design}\n"
    if note:
        user += f"Yêu cầu thêm của người làm video: {note}\n"
    user += f"\nHồ sơ tư liệu (chỉ dùng thông tin trong này):\n\n{profile_md[:30000]}"
    data = chat([{"role": "system", "content": system}, {"role": "user", "content": user}])
    return _clean(data, kind, lang)


def translate_script(script, lang="en"):
    """Dịch lời thoại và chữ trên màn hình sang ngôn ngữ khác (giữ nguyên image_prompt)."""
    target = "English" if lang == "en" else "Vietnamese"
    payload = {"title": script.get("title", ""),
               "scenes": [{"voiceover": s["voiceover"], "on_screen_text": s.get("on_screen_text", "")}
                          for s in script["scenes"]]}
    system = (f"Translate this narration script into natural, punchy spoken {target} for a short documentary video. "
              "Keep meaning and the honesty markers (\"legend says\", \"witnesses claim\"). "
              "Keep the same number of scenes in the same order. on_screen_text stays 2-5 words in CAPS. "
              'Return only JSON: {"title": "...", "scenes": [{"voiceover": "...", "on_screen_text": "..."}]}')
    data = chat([{"role": "system", "content": system},
                 {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}], temperature=0.3)
    tr = data.get("scenes") or []
    if len(tr) != len(script["scenes"]):
        raise LLMError("Bản dịch không khớp số cảnh, thử lại")
    out = json.loads(json.dumps(script))
    out["title"] = data.get("title") or out.get("title")
    out["lang"] = lang
    for s, t in zip(out["scenes"], tr):
        s["voiceover"] = t.get("voiceover") or s["voiceover"]
        s["on_screen_text"] = t.get("on_screen_text", s.get("on_screen_text", ""))
    return out
