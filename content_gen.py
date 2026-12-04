from __future__ import annotations

import json
import os
import random
import re
import time
from typing import Any

import requests

GEMINI_MODELS = [
    "gemini-3.8-flash",
    "gemini-3.5-flash-lite",
    "gemini-2.5-flash",
]


def _pick_topic(slot_cfg: dict[str, Any], recent_topics: set[str]) -> str:
    topics = list(slot_cfg.get("topics") or [])
    fresh = [t for t in topics if t not in recent_topics]
    pool = fresh if fresh else topics
    return random.choice(pool) if pool else "Chia sẻ kinh nghiệm hôn nhân và nuôi dạy con"


def _extract_json_block(raw_text: str) -> dict[str, Any]:
    text = raw_text.strip()
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, flags=re.DOTALL)
    if m:
        text = m.group(1)
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            text = text[start : end + 1]
    return json.loads(text)


def _call_gemini_json(prompt: str, api_key: str) -> dict[str, Any] | None:
    if not api_key:
        return None
    for model in GEMINI_MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.85,
                "responseMimeType": "application/json",
            },
        }
        for attempt in range(3):
            try:
                resp = requests.post(url, json=payload, timeout=45)
                if resp.status_code in (429, 500, 502, 503, 504):
                    time.sleep(2 * (attempt + 1))
                    continue
                if resp.status_code != 200:
                    print(f"[WARN] Gemini {model} HTTP {resp.status_code}: {resp.text[:200]}", flush=True)
                    break
                data = resp.json()
                candidates = data.get("candidates") or []
                if not candidates:
                    break
                parts = candidates[0].get("content", {}).get("parts") or []
                text = "".join(p.get("text", "") for p in parts)
                return _extract_json_block(text)
            except Exception as exc:
                print(f"[WARN] Gemini {model} attempt {attempt + 1} lỗi: {exc}", flush=True)
                time.sleep(2)
    return None


def _build_hashtags(default_hashtags: list[str], extra_hashtags: list[str] | None = None) -> str:
    """Always include channel hashtags (#BaoLongvsBaoAn #BoKenvsVoi #xuhuong) + topic-matched trending tags."""
    merged: list[str] = []
    seen: set[str] = set()
    for tag in list(default_hashtags) + list(extra_hashtags or []):
        t = str(tag).strip()
        if not t:
            continue
        if not t.startswith("#"):
            t = "#" + re.sub(r"\s+", "", t)
        low = t.lower()
        if low not in seen:
            seen.add(low)
            merged.append(t)
    return " ".join(merged[:8])


def _clean_photo_title(title: str) -> str:
    """TikTok photo title max 90 chars, no hashtags or URLs."""
    t = re.sub(r"https?://\S+", "", title or "")
    t = re.sub(r"#\S+", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    if len(t) > 85:
        t = t[:82].rstrip() + "..."
    return t


def _fallback_carousel(topic: str, slot_cfg: dict[str, Any], default_hashtags: list[str]) -> dict[str, Any]:
    pillar = slot_cfg.get("pillar", "morning_experience")
    is_tips = pillar == "noon_tips"
    badge = slot_cfg.get("badge", "CHIA SẺ CHO MẸ")
    if is_tips:
        slides = [
            {
                "type": "cover",
                "badge": badge,
                "headline": topic,
                "subheadline": "Áp dụng ngay hôm nay — đơn giản, nhẹ đầu, cực kỳ hiệu quả cho mẹ bận rộn.",
            },
            {
                "type": "content",
                "title": "3 bước làm cực nhanh",
                "points": [
                    "1. Chuẩn bị trước 10 phút: Chia việc nhỏ theo khung giờ cố định để không bị cuống khi con đòi.",
                    "2. Giảm cầu toàn, giữ nhịp đều: Làm gọn 80% mỗi ngày tốt hơn cố 100% rồi kiệt sức.",
                    "3. Rủ chồng và con cùng tham gia: Giao việc rõ ràng, cụ thể để cả nhà cùng có trách nhiệm.",
                ],
            },
            {
                "type": "closing",
                "title": "Điều quan trọng nhất",
                "points": [
                    "Một người mẹ bình an và đủ năng lượng là món quà lớn nhất cho cả gia đình.",
                    "Lưu lại bài này để áp dụng dần trong tuần này mẹ nhé!",
                ],
                "question": "Các chị em còn mẹo nào hay hơn không? Chia sẻ dưới bình luận cho hội mẹ bỉm học ké với nhé!",
            },
        ]
    else:
        slides = [
            {
                "type": "cover",
                "badge": badge,
                "headline": topic,
                "subheadline": "Lướt sang phải để đọc 3 điều giúp lòng nhẹ hơn mỗi ngày.",
            },
            {
                "type": "content",
                "title": "Những điều mẹ cần nhớ",
                "points": [
                    "1. Đừng ôm hết mọi thứ một mình: Mạnh mẽ không có nghĩa là không được phép nhờ chồng chia sẻ.",
                    "2. Cảm xúc của mẹ rất quan trọng: Cho phép mình nghỉ 15 phút mỗi ngày để nạp lại năng lượng.",
                    "3. Nói thẳng mong muốn thay vì im lặng: Sự rõ ràng giúp hôn nhân bớt hiểu lầm và bớt tủi thân.",
                ],
            },
            {
                "type": "closing",
                "title": "Nhắn gửi buổi sáng",
                "points": [
                    "Bạn đang làm rất tốt vai trò của một người vợ và người mẹ rồi.",
                    "Hôm nay hãy dịu dàng hơn với chính bản thân mình một chút nhé!",
                ],
                "question": "Chị em đọc tới đây thấy đúng nhất ở điểm số mấy? Bình luận tâm sự cùng nhau nhé!",
            },
        ]

    tags = _build_hashtags(default_hashtags, ["#MeBimSua", "#HonNhan", "#NuoiDayCon", "#TamSuPhuNu", "#xuhuongtiktok"])
    caption = (
        f"{topic}\n\n"
        f"Lướt xem hết 3 ảnh để lưu lại những điều thiết thực nhất cho hành trình hôn nhân và nuôi con nhé các chị em.\n"
        f"{slides[2]['question']}\n\n{tags}"
    )
    return {
        "format": "carousel",
        "topic": topic,
        "photo_title": _clean_photo_title(topic),
        "caption": caption,
        "slides": slides,
    }


def _fallback_video(topic: str, slot_cfg: dict[str, Any], default_hashtags: list[str]) -> dict[str, Any]:
    pillar = slot_cfg.get("pillar", "morning_deep_experience")
    is_debate = pillar == "evening_debate"
    if is_debate:
        voice_script = (
            f"{topic} "
            "Đây là câu chuyện khiến rất nhiều gia đình trẻ tranh cãi suốt thời gian qua. "
            "Một bên cho rằng đã là vợ chồng thì cần rõ ràng, công bằng và chia sẻ trách nhiệm cùng nhau, không thể dồn hết áp lực lên một người. "
            "Nhưng bên kia lại nói mỗi nhà mỗi cảnh, quan trọng là sự thấu hiểu và linh hoạt chứ không thể tính toán rạch ròi từng chút một. "
            "Thực tế có rất nhiều cặp đôi rạn nứt chỉ vì im lặng chịu đựng quá lâu mà không chịu ngồi lại thống nhất từ đầu. "
            "Còn quan điểm của bạn thì sao? Bạn đứng về phe nào trong chuyện này? "
            "Hãy để lại bình luận bên dưới để mọi người cùng tranh luận văn minh nhé!"
        )
        broll = ["couple talking home", "woman thinking window", "family dinner table", "parents home evening"]
        extra_tags = ["#TranhLuan", "#ChuyenVoChong", "#GocNhin"]
    else:
        voice_script = (
            f"{topic} "
            "Rất nhiều phụ nữ sau khi lập gia đình và sinh con thường quên mất bản thân mình cũng cần được lắng nghe và nghỉ ngơi. "
            "Chúng ta hay cố gắng làm tròn mọi việc từ bếp núc, chăm con đến đi làm, để rồi tối đến lại thấy tủi thân khi không ai hiểu. "
            "Kinh nghiệm quý nhất mà nhiều người mẹ đi trước rút ra là: hãy học cách chia sẻ sớm, nói rõ điều mình cần và cho phép bản thân được nghỉ ngơi đúng lúc. "
            "Mẹ có vui vẻ, bình an thì gia đình mới thực sự ấm êm và con cái mới lớn lên trong năng lượng tích cực. "
            "Bạn có thấy bóng dáng mình trong câu chuyện này không? Bình luận chia sẻ cùng Bảo Long với Bảo An nhé!"
        )
        broll = ["mother child playing", "happy family home", "mother smiling coffee", "parents walking with child"]
        extra_tags = ["#ChiaSeKinhNghiem", "#MeBim", "#HanhPhucGiaDinh"]

    tags = _build_hashtags(default_hashtags, extra_tags)
    caption = f"{topic}\n\nBạn nghĩ sao về vấn đề này? Bình luận bên dưới nhé!\n\n{tags}"
    return {
        "format": "video",
        "topic": topic,
        "hook_text": topic,
        "voice_script": voice_script,
        "caption": caption,
        "broll_queries": broll,
    }


def generate_post_content(
    slot_key: str,
    slot_cfg: dict[str, Any],
    config: dict[str, Any],
    recent_topics: set[str],
    gemini_api_key: str | None = None,
) -> dict[str, Any]:
    api_key = gemini_api_key if gemini_api_key is not None else os.getenv("GEMINI_API_KEY", "").strip()
    topic = _pick_topic(slot_cfg, recent_topics)
    audience = config.get("audience", "Phụ nữ 20-45 tuổi đang trong hôn nhân và nuôi con")
    channel_name = config.get("channel_name", "Bảo Long vs Bảo An")
    channel_spoken = config.get("channel_spoken_name", "Bảo Long với Bảo An")
    default_hashtags = config.get("default_hashtags", [])
    fmt = slot_cfg.get("format", "carousel")
    pillar = slot_cfg.get("pillar", "morning_experience")
    badge = slot_cfg.get("badge", "CHIA SẺ")

    if fmt == "carousel":
        pillar_desc = (
            "MẸO HAY THỰC TẾ BUỔI TRƯA (dễ áp dụng ngay, ngắn gọn, có giá trị lưu lại cao)"
            if pillar == "noon_tips"
            else "CHIA SẺ KINH NGHIỆM BUỔI SÁNG (chạm cảm xúc, sâu sắc, ấm áp, giúp người mẹ nhẹ lòng)"
        )
        prompt = f"""
Bạn là biên tập viên TikTok chuyên xây dựng nội dung cho tệp khán giả: {audience}.
Kênh: {channel_name}.
Khung giờ {slot_key}:00 — Dạng bài: ẢNH CUỘN (Photo Carousel đúng 3 ảnh dọc 9:16).
Định hướng nội dung: {pillar_desc}.
Chủ đề hôm nay: "{topic}"

Yêu cầu nghiêm ngặt:
- Viết bằng tiếng Việt tự nhiên, gần gũi, đời thường, KHÔNG sáo rỗng, KHÔNG dùng từ ngữ nhạy cảm vi phạm chính sách TikTok.
- Trả về DUY NHẤT một JSON hợp lệ theo cấu trúc sau:
{{
  "photo_title": "Tiêu đề ngắn gọn dưới 75 ký tự, KHÔNG có hashtag hay emoji thừa",
  "caption": "Caption đầy đủ 3-5 dòng lôi cuốn, có câu hỏi mở kéo bình luận, không cần gắn hashtag ở đây",
  "extra_hashtags": ["#Hashtag1", "#Hashtag2", "#Hashtag3", "#Hashtag4", "#Hashtag5"],
  "note_hashtags": "Tự sinh 4-5 hashtag tiếng Việt không dấu sát đúng chủ đề bài đăng và có sức đẩy lên xu hướng TikTok (ví dụ #tamsuphunu #honnhan #nuoidaycon #meohay #mebimsua #xuhuongtiktok — KHÔNG lặp lại #BaoLongvsBaoAn #BoKenvsVoi #xuhuong vì hệ thống tự gắn sẵn)",
  "slides": [
    {{
      "type": "cover",
      "badge": "{badge}",
      "headline": "Tiêu đề bìa cực cuốn 8-15 từ, đánh trúng tâm lý phụ nữ có gia đình",
      "subheadline": "1 câu phụ ngắn 10-18 từ tạo tò mò để người xem vuốt sang ảnh 2"
    }},
    {{
      "type": "content",
      "title": "Tiêu đề ảnh 2 ngắn gọn (4-7 từ)",
      "points": [
        "1. Ý chính ngắn: Giải thích cực thực tế, súc tích (18-28 từ)",
        "2. Ý chính ngắn: Giải thích cực thực tế, súc tích (18-28 từ)",
        "3. Ý chính ngắn: Giải thích cực thực tế, súc tích (18-28 từ)"
      ]
    }},
    {{
      "type": "closing",
      "title": "Tiêu đề ảnh 3 ngắn gọn (4-7 từ)",
      "points": [
        "1 câu chốt sâu sắc hoặc mẹo cộng thêm (16-26 từ)",
        "1 lời nhắc ấm áp / kêu gọi bấm Lưu bài (12-20 từ)"
      ],
      "question": "1 câu hỏi mở chạm tâm lý để chị em bình luận rôm rả (12-22 từ)"
    }}
  ]
}}
"""
        data = _call_gemini_json(prompt, api_key)
        if data and isinstance(data.get("slides"), list) and len(data["slides"]) == 3:
            tags = _build_hashtags(default_hashtags, data.get("extra_hashtags"))
            caption_body = str(data.get("caption", "")).strip()
            full_caption = f"{caption_body}\n\n{tags}".strip()
            return {
                "format": "carousel",
                "topic": topic,
                "photo_title": _clean_photo_title(str(data.get("photo_title") or topic)),
                "caption": full_caption,
                "slides": data["slides"],
            }
        return _fallback_carousel(topic, slot_cfg, default_hashtags)

    # Video 9:16 format
    if pillar == "evening_debate":
        style_guide = (
            "CHỦ ĐỀ TRANH LUẬN / TRANH CÃI BUỔI TỐI (19:00): "
            "Mở đầu bằng 1 câu hook đánh thẳng vào mâu thuẫn thực tế khiến người xem dừng lại ngay trong 3 giây đầu. "
            "Trình bày công tâm CẢ HAI LUỒNG Ý KIẾN (phe đồng ý nói gì, phe phản đối nói gì) để ai xem cũng thấy mình trong đó và muốn nhảy vào bình luận bảo vệ quan điểm. "
            "Kết thúc bằng câu hỏi trực diện mời người xem chọn phe và bình luận. "
            "Giữ ngôn từ sắc sảo, đời thực nhưng văn minh, KHÔNG công kích cá nhân, KHÔNG vi phạm tiêu chuẩn cộng đồng."
        )
    else:
        style_guide = (
            "CHIA SẺ KINH NGHIỆM SÂU SẮC BUỔI SÁNG (09:00): "
            "Mở đầu bằng 1 câu chạm đúng nỗi lòng của phụ nữ đang làm vợ, làm mẹ. "
            "Chia sẻ 2-3 góc nhìn hoặc bài học thực tế, dễ đồng cảm, ấm áp và tích cực. "
            "Kết thúc bằng câu hỏi nhẹ nhàng mời chị em chia sẻ câu chuyện của mình."
        )

    prompt = f"""
Bạn là biên kịch TikTok chuyên viết kịch bản video ngắn 35-45 giây cho tệp khán giả: {audience}.
Khi nhắc tên kênh trong lời thoại, viết là "{channel_spoken}" (không viết "vs").
Khung giờ {slot_key}:00 — Định hướng: {style_guide}
Chủ đề hôm nay: "{topic}"

Trả về DUY NHẤT một JSON hợp lệ:
{{
  "hook_text": "Tiêu đề ngắn hiện trên đầu video (8-14 từ, cực thu hút)",
  "voice_script": "Lời đọc tiếng Việt tự nhiên dài khoảng 105-135 từ (đọc khoảng 35-45 giây), chia câu rõ ràng, không chứa emoji hay hashtag hay ký tự đặc biệt",
  "caption": "Caption đăng TikTok 2-4 dòng cuốn hút, có câu hỏi kích thích bình luận (chưa cần hashtag)",
  "extra_hashtags": ["#Hashtag1", "#Hashtag2", "#Hashtag3", "#Hashtag4", "#Hashtag5"],
  "note_hashtags": "Tự sinh 4-5 hashtag tiếng Việt không dấu sát đúng chủ đề bài đăng và có sức đẩy lên xu hướng TikTok (ví dụ #tamsuphunu #honnhan #nuoidaycon #meohay #mebimsua #xuhuongtiktok — KHÔNG lặp lại #BaoLongvsBaoAn #BoKenvsVoi #xuhuong vì hệ thống tự gắn sẵn)",
  "broll_queries": ["3-4 cụm từ tiếng Anh ngắn 2-4 từ để tìm video nền trên Pixabay, ví dụ: couple talking home, mother child playing"]
}}
"""
    data = _call_gemini_json(prompt, api_key)
    if data and data.get("voice_script"):
        tags = _build_hashtags(default_hashtags, data.get("extra_hashtags"))
        caption_body = str(data.get("caption", "")).strip() or topic
        full_caption = f"{caption_body}\n\n{tags}".strip()
        return {
            "format": "video",
            "topic": topic,
            "hook_text": str(data.get("hook_text") or topic).strip(),
            "voice_script": str(data.get("voice_script")).strip(),
            "caption": full_caption,
            "broll_queries": list(data.get("broll_queries") or []),
        }
    return _fallback_video(topic, slot_cfg, default_hashtags)
