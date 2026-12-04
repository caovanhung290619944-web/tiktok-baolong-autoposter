from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from carousel_gen import render_carousel_slides
from content_gen import generate_post_content
from video_gen import build_tiktok_video
from zernio_client import ZernioClient

VN_TZ = timezone(timedelta(hours=7))
BASE_DIR = Path(__file__).resolve().parent


def load_json(path: Path, default: Any) -> Any:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return default


def save_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def detect_vn_slot(slots: dict[str, Any]) -> str:
    now_vn = datetime.now(VN_TZ)
    hour = now_vn.hour
    # Map current Vietnam hour to nearest configured slot (06, 09, 12, 19)
    slot_hours = sorted(int(k) for k in slots.keys())
    best = min(slot_hours, key=lambda sh: abs(sh - hour))
    return f"{best:02d}"


def main() -> None:
    parser = argparse.ArgumentParser(description="TikTok Auto Poster via Zernio API")
    parser.add_argument("--slot", default="", help="Override slot: 06, 09, 12, 19")
    parser.add_argument("--dry-run", action="store_true", help="Generate media only, do not publish")
    parser.add_argument("--draft", action="store_true", help="Upload as TikTok draft instead of public post")
    args = parser.parse_args()

    config_path = BASE_DIR / os.getenv("CONFIG_FILE", "config.json")
    history_path = BASE_DIR / os.getenv("HISTORY_FILE", "posted_history.json")
    output_dir = BASE_DIR / "output"
    work_dir = output_dir / "work"
    output_dir.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)

    config = load_json(config_path, {})
    history = load_json(history_path, {"posted": []})
    slots = config.get("slots") or {}

    slot_key = (args.slot or os.getenv("SLOT_OVERRIDE", "")).strip()
    if not slot_key or slot_key == "auto":
        slot_key = detect_vn_slot(slots)
    if slot_key not in slots:
        raise ValueError(f"Khung giờ không hợp lệ: '{slot_key}'. Hỗ trợ: {list(slots.keys())}")

    slot_cfg = slots[slot_key]
    dry_run = args.dry_run or os.getenv("DRY_RUN", "false").strip().lower() == "true"
    is_draft = args.draft or os.getenv("TIKTOK_DRAFT", "false").strip().lower() == "true"

    now_vn = datetime.now(VN_TZ)
    print(f"=== TikTok Auto Poster | {now_vn.strftime('%Y-%m-%d %H:%M VN')} | Slot {slot_key}:00 ===", flush=True)
    print(f"[INFO] {slot_cfg.get('label')} | Format: {slot_cfg.get('format')} | Dry-run: {dry_run}", flush=True)

    # Keep last 45 posted topics to avoid repeating
    recent_topics = {
        str(item.get("topic", ""))
        for item in (history.get("posted") or [])[-45:]
        if item.get("topic")
    }

    content = generate_post_content(
        slot_key=slot_key,
        slot_cfg=slot_cfg,
        config=config,
        recent_topics=recent_topics,
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
    )
    print(f"[OK] Đã tạo nội dung chủ đề: {content['topic']}", flush=True)

    channel_name = config.get("channel_name", "Bảo Long vs Bảo An")
    channel_handle = config.get("channel_handle", "@conlaken2025")
    spoken_channel = config.get("channel_spoken_name", "Bảo Long với Bảo An")
    theme = slot_cfg.get("theme", "warm_cream")
    badge = slot_cfg.get("badge", "CHIA SẺ")
    cta = slot_cfg.get("cta", "")

    media_paths: list[Path] = []
    if content["format"] == "carousel":
        carousel_dir = output_dir / f"carousel_{slot_key}"
        media_paths = render_carousel_slides(
            slides=content["slides"],
            output_dir=carousel_dir,
            theme=theme,
            badge_text=badge,
            channel_name=channel_name,
            channel_handle=channel_handle,
        )
        print(f"[OK] Đã tạo {len(media_paths)} ảnh cuộn 1080x1920 tại {carousel_dir}", flush=True)
    else:
        voice_cfg = config.get("voice") or {}
        is_evening = slot_cfg.get("pillar") == "evening_debate"
        rate = voice_cfg.get("evening_rate", "+14%") if is_evening else voice_cfg.get("morning_rate", "+10%")
        out_mp4 = output_dir / f"tiktok_video_{slot_key}.mp4"
        build_tiktok_video(
            hook_text=content["hook_text"],
            voice_script=content["voice_script"],
            badge_text=badge,
            cta_text=cta,
            channel_name=channel_name,
            channel_handle=channel_handle,
            spoken_channel=spoken_channel,
            theme=theme,
            out_mp4=out_mp4,
            work_dir=work_dir / f"slot_{slot_key}",
            voice=voice_cfg.get("name", "vi-VN-HoaiMyNeural"),
            rate=rate,
            pitch=voice_cfg.get("pitch", "-1Hz"),
            broll_queries=content.get("broll_queries"),
            pixabay_api_key=os.getenv("PIXABAY_API_KEY", "").strip(),
        )
        media_paths = [out_mp4]
        print(f"[OK] Đã dựng video 9:16 tại {out_mp4}", flush=True)

    # Save generated caption & metadata for easy inspection
    meta_out = output_dir / f"post_meta_{slot_key}.json"
    save_json(meta_out, content)

    if dry_run:
        print("[DRY RUN] Hoàn tất tạo nội dung & media. Không đăng lên TikTok.", flush=True)
        return

    zernio_api_key = os.getenv("ZERNIO_API_KEY", "").strip()
    zernio_account_id = os.getenv("ZERNIO_ACCOUNT_ID", "").strip() or config.get("zernio_account_id", "")
    client = ZernioClient(api_key=zernio_api_key, account_id=zernio_account_id)

    if content["format"] == "carousel":
        res = client.publish_tiktok_carousel(
            slide_paths=media_paths,
            photo_title=content["photo_title"],
            caption=content["caption"],
            is_draft=is_draft,
        )
    else:
        res = client.publish_tiktok_video(
            video_path=media_paths[0],
            caption=content["caption"],
            is_draft=is_draft,
        )

    post_id = res.get("id") or res.get("_id") or res.get("post", {}).get("_id") or "unknown"
    print(f"[SUCCESS] Đã gửi bài lên TikTok qua Zernio! Post ID: {post_id}", flush=True)

    history.setdefault("posted", []).append(
        {
            "timestamp_vn": now_vn.isoformat(),
            "slot": slot_key,
            "format": content["format"],
            "topic": content["topic"],
            "zernio_post_id": post_id,
        }
    )
    history["posted"] = history["posted"][-200:]
    save_json(history_path, history)


if __name__ == "__main__":
    main()
