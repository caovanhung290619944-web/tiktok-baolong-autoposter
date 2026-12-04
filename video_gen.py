from __future__ import annotations

import asyncio
import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any

import edge_tts
import requests
from PIL import Image, ImageDraw

from carousel_gen import (
    FONT_BOLD_CANDIDATES,
    FONT_REGULAR_CANDIDATES,
    THEMES,
    create_gradient,
    load_font,
    strip_unsupported_emojis,
    wrap_text,
)

DEFAULT_VOICE = "vi-VN-HoaiMyNeural"
DEFAULT_BROLL_QUERIES = [
    "mother child home",
    "happy family living room",
    "couple talking home",
    "woman drinking coffee morning",
    "family dinner table",
]


def _clean_for_speech(text: str, spoken_channel: str = "Bảo Long với Bảo An") -> str:
    text = re.sub(r"https?://\S+", "", text or "")
    text = re.sub(r"#\S+", "", text)
    text = strip_unsupported_emojis(text)
    text = re.sub(r"(?i)bảo\s+long\s+vs\.?\s+bảo\s+an", spoken_channel, text)
    text = re.sub(r"(?i)\bvs\.?\b", "với", text)
    text = re.sub(r"[•✅👉💡🔥📰📌*`]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _probe_duration(media_path: Path) -> float:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "json",
        str(media_path),
    ]
    out = subprocess.check_output(cmd, text=True)
    return float(json.loads(out)["format"]["duration"])


async def _synthesize_tts_async(
    text: str,
    audio_path: Path,
    voice: str = DEFAULT_VOICE,
    rate: str = "+10%",
    pitch: str = "-1Hz",
) -> list[dict[str, Any]]:
    communicate = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch)
    events: list[dict[str, Any]] = []
    with open(audio_path, "wb") as f:
        async for chunk in communicate.stream():
            ctype = chunk.get("type")
            if ctype == "audio":
                f.write(chunk["data"])
            elif ctype in ("WordBoundary", "SentenceBoundary"):
                offset_s = float(chunk.get("offset", 0)) / 10_000_000.0
                dur_s = float(chunk.get("duration", 0)) / 10_000_000.0
                txt = str(chunk.get("text", "")).strip()
                if txt:
                    events.append({"start": offset_s, "end": offset_s + max(dur_s, 0.12), "text": txt})
    return events


def _format_ass_time(seconds: float) -> str:
    seconds = max(0.0, seconds)
    hrs = int(seconds // 3600)
    mins = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    cs = int(round((seconds - int(seconds)) * 100))
    if cs >= 100:
        secs += 1
        cs = 0
    return f"{hrs}:{mins:02d}:{secs:02d}.{cs:02d}"


def _group_timings(events: list[dict[str, Any]], max_words: int = 6, max_chars: int = 32) -> list[tuple[float, float, str]]:
    chunks: list[tuple[float, float, str]] = []
    cur_words: list[str] = []
    cur_start = 0.0
    cur_end = 0.0

    for ev in events:
        word = ev["text"].strip()
        if not word:
            continue
        st = ev["start"]
        en = ev["end"]
        trial = " ".join(cur_words + [word])
        ends_sent = word.endswith((".", "!", "?", ";", ":"))

        if cur_words and (len(cur_words) >= max_words or len(trial) > max_chars):
            chunks.append((cur_start, max(cur_end, st), " ".join(cur_words)))
            cur_words = [word]
            cur_start = st
            cur_end = en
        else:
            if not cur_words:
                cur_start = st
            cur_words.append(word)
            cur_end = en

        if ends_sent and cur_words:
            chunks.append((cur_start, cur_end, " ".join(cur_words)))
            cur_words = []

    if cur_words:
        chunks.append((cur_start, cur_end, " ".join(cur_words)))
    return chunks


def _fallback_phrase_timings(spoken: str, total_audio_dur: float) -> list[tuple[float, float, str]]:
    words = spoken.split()
    if not words:
        return []
    groups: list[str] = []
    for i in range(0, len(words), 6):
        groups.append(" ".join(words[i : i + 6]))
    step = total_audio_dur / max(len(groups), 1)
    return [(i * step, (i + 1) * step, g) for i, g in enumerate(groups)]


def _split_two_lines(text: str, max_line_chars: int = 22) -> str:
    """Split subtitle text cleanly into 2 balanced lines using ASS \\N so it never overflows."""
    words = text.split()
    if len(text) <= max_line_chars or len(words) < 3:
        return text
    best_idx = len(words) // 2
    best_diff = 10**9
    for i in range(1, len(words)):
        l1 = " ".join(words[:i])
        l2 = " ".join(words[i:])
        diff = abs(len(l1) - len(l2))
        if diff < best_diff:
            best_diff = diff
            best_idx = i
    return " ".join(words[:best_idx]) + r"\N" + " ".join(words[best_idx:])


def _write_ass_subtitles(
    cues: list[tuple[float, float, str]],
    ass_path: Path,
    font_name: str,
    is_debate: bool = False,
) -> None:
    # WrapStyle: 0 = smart balanced wrapping; MarginL=80, MarginR=160 keeps text well inside TikTok safe zone
    primary = "&H006CD6FF" if is_debate else "&H00FFFFFF"  # Gold/yellow-white for debate, crisp white for warm sharing
    outline = "&H00120810" if is_debate else "&H00261A16"
    back = "&H80000000"
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font_name},54,{primary},&H0000FFFF,{outline},{back},-1,0,0,0,100,100,0,0,1,4.0,1.5,2,80,160,470,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    for st, en, text in cues:
        clean = text.replace("{", "").replace("}", "").replace("\n", " ").strip()
        if not clean:
            continue
        formatted = _split_two_lines(clean, max_line_chars=22)
        # Offset +0.2s to match audio adelay
        lines.append(f"Dialogue: 0,{_format_ass_time(st + 0.2)},{_format_ass_time(en + 0.2)},Default,,0,0,0,,{formatted}\n")
    ass_path.write_text("".join(lines), encoding="utf-8")


def _fetch_pixabay_clips(queries: list[str], api_key: str, work_dir: Path, target_count: int = 4) -> list[Path]:
    clips: list[Path] = []
    seen_ids: set[int] = set()
    for q in queries or DEFAULT_BROLL_QUERIES:
        if len(clips) >= target_count:
            break
        try:
            resp = requests.get(
                "https://pixabay.com/api/videos/",
                params={"key": api_key, "q": q, "per_page": 6, "safesearch": "true"},
                timeout=20,
            )
            if resp.status_code != 200:
                continue
            hits = resp.json().get("hits") or []
            for hit in hits:
                if len(clips) >= target_count:
                    break
                vid = int(hit.get("id", 0))
                if vid in seen_ids:
                    continue
                videos = hit.get("videos") or {}
                cand = videos.get("medium") or videos.get("small") or videos.get("large")
                if not cand or not cand.get("url"):
                    continue
                seen_ids.add(vid)
                dest = work_dir / f"broll_{len(clips) + 1}.mp4"
                with requests.get(cand["url"], stream=True, timeout=30) as r:
                    if r.status_code != 200:
                        continue
                    with open(dest, "wb") as f:
                        for chunk in r.iter_content(chunk_size=131072):
                            if chunk:
                                f.write(chunk)
                if dest.exists() and dest.stat().st_size > 100_000:
                    clips.append(dest)
        except Exception as exc:
            print(f"[WARN] Tải video nền Pixabay '{q}' lỗi: {exc}", flush=True)
    return clips


def _build_broll_bg(clips: list[Path], total_dur: float, out_bg: Path, is_debate: bool) -> Path:
    n = len(clips)
    xfade_d = 0.45
    seg_dur = max((total_dur + xfade_d * (n - 1)) / max(n, 1) + 0.3, 4.0)

    inputs: list[str] = []
    filters: list[str] = []
    eq_filter = "eq=brightness=-0.18:contrast=1.12:saturation=0.82" if is_debate else "eq=brightness=-0.12:contrast=1.05:saturation=0.95"
    for i, c in enumerate(clips):
        inputs.extend(["-stream_loop", "-1", "-t", f"{seg_dur:.2f}", "-i", str(c)])
        filters.append(
            f"[{i}:v]scale=1080:1920:force_original_aspect_ratio=increase,"
            f"crop=1080:1920,fps=30,setsar=1,format=yuv420p,{eq_filter}[v{i}]"
        )

    if n == 1:
        fc = f"{filters[0]};[v0]trim=duration={total_dur:.3f},setpts=PTS-STARTPTS[vout]"
    else:
        chain = ""
        cur = "v0"
        offset = seg_dur - xfade_d
        for i in range(1, n):
            nxt = f"vx{i}"
            chain += f"[{cur}][v{i}]xfade=transition=fade:duration={xfade_d:.2f}:offset={offset:.2f}[{nxt}];"
            cur = nxt
            offset += seg_dur - xfade_d
        fc = ";".join(filters) + ";" + chain + f"[{cur}]trim=duration={total_dur:.3f},setpts=PTS-STARTPTS[vout]"

    cmd = [
        "ffmpeg",
        "-y",
        *inputs,
        "-filter_complex",
        fc,
        "-map",
        "[vout]",
        "-an",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "24",
        "-pix_fmt",
        "yuv420p",
        str(out_bg),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    return out_bg


def _render_hud_overlay(
    hook_text: str,
    badge_text: str,
    cta_text: str,
    channel_name: str,
    channel_handle: str,
    theme: str,
    out_png: Path,
    solid_bg: bool = False,
) -> Path:
    W, H = 1080, 1920
    palette = THEMES.get(theme, THEMES["warm_rose"])
    is_debate = theme == "debate_red_black"

    if solid_bg:
        base = create_gradient(W, H, palette["bg_top"], palette["bg_mid"], palette["bg_bot"]).convert("RGBA")
    else:
        base = Image.new("RGBA", (W, H), (0, 0, 0, 0))

    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Top title card inside TikTok safe zone (y=190..760, x=72..920)
    LEFT_X, RIGHT_X = 72, 920
    CARD_W = RIGHT_X - LEFT_X

    card_fill = (24, 8, 12, 215) if is_debate else (255, 250, 245, 224)
    card_border = palette["card_border"]

    font_badge = load_font(FONT_BOLD_CANDIDATES, 28)
    badge = strip_unsupported_emojis(badge_text).upper()
    bb = draw.textbbox((0, 0), badge, font=font_badge)
    bw = (bb[2] - bb[0]) + 48
    bh = 56

    hook = strip_unsupported_emojis(hook_text)
    font_h = load_font(FONT_BOLD_CANDIDATES, 54)
    lines = wrap_text(draw, hook, font_h, CARD_W - 76)
    if len(lines) > 4:
        font_h = load_font(FONT_BOLD_CANDIDATES, 46)
        lines = wrap_text(draw, hook, font_h, CARD_W - 76)

    text_h = 0
    for l in lines:
        lb = draw.textbbox((0, 0), l, font=font_h)
        text_h += (lb[3] - lb[1]) + 18

    card_top = 200
    card_bot = card_top + 42 + bh + 28 + text_h + 36
    draw.rounded_rectangle(
        (LEFT_X, card_top, RIGHT_X, card_bot),
        radius=34,
        fill=card_fill,
        outline=card_border,
        width=3,
    )

    bx = LEFT_X + 38
    by = card_top + 36
    draw.rounded_rectangle((bx, by, bx + bw, by + bh), radius=28, fill=palette["badge_bg"])
    draw.text((bx + 24, by + 11), badge, font=font_badge, fill=palette["badge_fg"])

    ty = by + bh + 28
    for l in lines:
        draw.text((LEFT_X + 38, ty), l, font=font_h, fill=palette["title_fg"])
        lb = draw.textbbox((0, 0), l, font=font_h)
        ty += (lb[3] - lb[1]) + 18

    # Bottom CTA pill above TikTok caption overlay — auto-wrapped onto 1-2 lines so it never overflows
    font_cta = load_font(FONT_BOLD_CANDIDATES, 28)
    cta = strip_unsupported_emojis(cta_text)
    cta_bg = (24, 8, 12, 200) if is_debate else (74, 42, 32, 195)
    cta_fg = (255, 214, 108, 255) if is_debate else (255, 250, 245, 255)
    cta_lines = wrap_text(draw, cta, font_cta, CARD_W - 60)[:2]
    cta_text_h = sum((draw.textbbox((0, 0), l, font=font_cta)[3] - draw.textbbox((0, 0), l, font=font_cta)[1]) + 10 for l in cta_lines)
    cta_top = 1520
    cta_bot = cta_top + max(68, cta_text_h + 26)
    draw.rounded_rectangle((LEFT_X, cta_top, RIGHT_X, cta_bot), radius=24, fill=cta_bg)
    cy = cta_top + 16
    for l in cta_lines:
        draw.text((LEFT_X + 30, cy), l, font=font_cta, fill=cta_fg)
        lb = draw.textbbox((0, 0), l, font=font_cta)
        cy += (lb[3] - lb[1]) + 10

    # Small brand watermark top-right of card
    font_brand = load_font(FONT_REGULAR_CANDIDATES, 24)
    brand = strip_unsupported_emojis(f"{channel_name} • {channel_handle}")
    draw.text((LEFT_X + 12, card_bot + 16), brand, font=font_brand, fill=(255, 255, 255, 210) if not solid_bg or is_debate else palette["muted_fg"])

    final_img = Image.alpha_composite(base, overlay)
    if solid_bg:
        final_img = final_img.convert("RGB")
    final_img.save(out_png, format="PNG")
    return out_png


def build_tiktok_video(
    hook_text: str,
    voice_script: str,
    badge_text: str,
    cta_text: str,
    channel_name: str,
    channel_handle: str,
    spoken_channel: str,
    theme: str,
    out_mp4: Path,
    work_dir: Path,
    voice: str = DEFAULT_VOICE,
    rate: str = "+10%",
    pitch: str = "-1Hz",
    broll_queries: list[str] | None = None,
    pixabay_api_key: str = "",
) -> Path:
    work_dir.mkdir(parents=True, exist_ok=True)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    spoken = _clean_for_speech(voice_script, spoken_channel=spoken_channel)
    audio_mp3 = work_dir / "voice.mp3"
    ass_path = work_dir / "subtitles.ass"

    events = asyncio.run(_synthesize_tts_async(spoken, audio_mp3, voice=voice, rate=rate, pitch=pitch))
    audio_dur = _probe_duration(audio_mp3)
    total_dur = max(audio_dur + 0.8, 6.0)
    print(f"[OK] Giọng đọc TikTok hoàn tất: {total_dur:.1f}s ({len(spoken.split())} từ, rate={rate}).", flush=True)

    cues = _group_timings(events) if events else []
    if not cues:
        cues = _fallback_phrase_timings(spoken, audio_dur)

    is_debate = theme == "debate_red_black"
    font_name = "Noto Sans" if os.path.exists("/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf") else "Segoe UI"
    _write_ass_subtitles(cues, ass_path, font_name=font_name, is_debate=is_debate)

    ass_escaped = str(ass_path.resolve()).replace("\\", "/").replace(":", "\\:")
    fade_out_start = max(total_dur - 0.5, 0.5)
    progress_color = "0xFF2E43" if is_debate else "0xB86C56"
    af = f"adelay=200|200,apad=whole_dur={total_dur:.3f},loudnorm=I=-14:TP=-1.5:LRA=11"

    broll_bg: Path | None = None
    if pixabay_api_key:
        clips = _fetch_pixabay_clips(broll_queries or DEFAULT_BROLL_QUERIES, pixabay_api_key, work_dir, target_count=4)
        if clips:
            try:
                broll_bg = _build_broll_bg(clips, total_dur, work_dir / "broll_bg.mp4", is_debate=is_debate)
                print(f"[OK] Đã ghép {len(clips)} cảnh video nền Pixabay ({total_dur:.1f}s).", flush=True)
            except Exception as exc:
                print(f"[WARN] Ghép video nền lỗi, chuyển sang nền gradient: {exc}", flush=True)
                broll_bg = None

    if broll_bg is not None and broll_bg.exists():
        hud_png = _render_hud_overlay(
            hook_text=hook_text,
            badge_text=badge_text,
            cta_text=cta_text,
            channel_name=channel_name,
            channel_handle=channel_handle,
            theme=theme,
            out_png=work_dir / "hud.png",
            solid_bg=False,
        )
        fc = (
            f"[0:v][1:v]overlay=0:0,"
            f"drawbox=x=72:y=1500:w='max(12,min(848,848*t/{total_dur:.3f}))':h=10:color={progress_color}@0.95:t=fill,"
            f"ass='{ass_escaped}',"
            f"fade=t=in:st=0:d=0.35,"
            f"fade=t=out:st={fade_out_start:.3f}:d=0.45[vfinal]"
        )
        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            str(broll_bg),
            "-i",
            str(hud_png),
            "-i",
            str(audio_mp3),
            "-filter_complex",
            fc,
            "-map",
            "[vfinal]",
            "-map",
            "2:a",
            "-af",
            af,
            "-t",
            f"{total_dur:.3f}",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "23",
            "-pix_fmt",
            "yuv420p",
            "-r",
            "30",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            "44100",
            "-shortest",
            "-movflags",
            "+faststart",
            str(out_mp4),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        return out_mp4

    # Fallback: clean editorial vertical gradient video
    bg_png = _render_hud_overlay(
        hook_text=hook_text,
        badge_text=badge_text,
        cta_text=cta_text,
        channel_name=channel_name,
        channel_handle=channel_handle,
        theme=theme,
        out_png=work_dir / "bg_solid.png",
        solid_bg=True,
    )
    vf = (
        f"scale=1080:1920,setsar=1,"
        f"drawbox=x=72:y=1500:w='max(12,min(848,848*t/{total_dur:.3f}))':h=10:color={progress_color}@0.95:t=fill,"
        f"ass='{ass_escaped}',"
        f"fade=t=in:st=0:d=0.35,"
        f"fade=t=out:st={fade_out_start:.3f}:d=0.45"
    )
    cmd = [
        "ffmpeg",
        "-y",
        "-loop",
        "1",
        "-framerate",
        "30",
        "-t",
        f"{total_dur:.3f}",
        "-i",
        str(bg_png),
        "-i",
        str(audio_mp3),
        "-vf",
        vf,
        "-af",
        af,
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "21",
        "-pix_fmt",
        "yuv420p",
        "-r",
        "30",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-ar",
        "44100",
        "-shortest",
        "-movflags",
        "+faststart",
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    return out_mp4
