from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

FONT_BOLD_CANDIDATES = [
    "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
    "/usr/share/fonts/opentype/noto/NotoSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "C:/Windows/Fonts/segoeuib.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/tahomabd.ttf",
]

FONT_REGULAR_CANDIDATES = [
    "/usr/share/fonts/truetype/noto/NotoSans-SemiBold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "C:/Windows/Fonts/segoeui.ttf",
    "C:/Windows/Fonts/arial.ttf",
]

# Warm feminine editorial themes for women 20-45 + high-contrast debate theme
THEMES: dict[str, dict[str, Any]] = {
    "warm_cream": {
        "bg_top": (252, 245, 236),
        "bg_mid": (246, 233, 219),
        "bg_bot": (237, 217, 198),
        "card_bg": (255, 252, 248, 242),
        "card_border": (205, 155, 125, 170),
        "badge_bg": (168, 92, 72, 255),
        "badge_fg": (255, 250, 245, 255),
        "title_fg": (74, 42, 32, 255),
        "body_fg": (62, 46, 40, 255),
        "muted_fg": (135, 96, 80, 255),
        "accent": (184, 108, 86, 255),
        "accent_soft": (244, 224, 212, 255),
        "pill_bg": (168, 92, 72, 36),
        "pill_fg": (132, 68, 52, 255),
    },
    "warm_terracotta": {
        "bg_top": (251, 241, 234),
        "bg_mid": (243, 224, 212),
        "bg_bot": (232, 204, 188),
        "card_bg": (255, 251, 247, 245),
        "card_border": (196, 126, 98, 175),
        "badge_bg": (152, 76, 56, 255),
        "badge_fg": (255, 251, 247, 255),
        "title_fg": (68, 34, 26, 255),
        "body_fg": (58, 40, 34, 255),
        "muted_fg": (132, 84, 68, 255),
        "accent": (176, 90, 66, 255),
        "accent_soft": (245, 220, 206, 255),
        "pill_bg": (152, 76, 56, 36),
        "pill_fg": (126, 58, 42, 255),
    },
    "warm_rose": {
        "bg_top": (252, 242, 240),
        "bg_mid": (242, 222, 218),
        "bg_bot": (228, 198, 194),
        "card_bg": (255, 251, 250, 242),
        "card_border": (192, 130, 124, 170),
        "badge_bg": (166, 82, 86, 255),
        "badge_fg": (255, 250, 248, 255),
        "title_fg": (76, 36, 40, 255),
        "body_fg": (62, 40, 42, 255),
        "muted_fg": (138, 86, 90, 255),
        "accent": (178, 94, 96, 255),
        "accent_soft": (246, 224, 222, 255),
        "pill_bg": (166, 82, 86, 36),
        "pill_fg": (136, 62, 66, 255),
    },
    "debate_red_black": {
        "bg_top": (22, 8, 12),
        "bg_mid": (108, 14, 28),
        "bg_bot": (16, 6, 10),
        "card_bg": (28, 10, 14, 232),
        "card_border": (235, 54, 72, 210),
        "badge_bg": (226, 28, 48, 255),
        "badge_fg": (255, 255, 255, 255),
        "title_fg": (255, 255, 255, 255),
        "body_fg": (246, 238, 238, 255),
        "muted_fg": (255, 214, 108, 255),
        "accent": (245, 58, 76, 255),
        "accent_soft": (68, 16, 24, 255),
        "pill_bg": (245, 58, 76, 55),
        "pill_fg": (255, 214, 108, 255),
    },
}


def strip_unsupported_emojis(text: str) -> str:
    cleaned = "".join(ch for ch in (text or "") if ord(ch) <= 0xFFFF)
    return re.sub(r"\s+", " ", cleaned).strip()


def load_font(candidates: list[str], size: int) -> ImageFont.FreeTypeFont:
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def create_gradient(
    width: int,
    height: int,
    top: tuple[int, int, int],
    mid: tuple[int, int, int],
    bot: tuple[int, int, int],
) -> Image.Image:
    img = Image.new("RGB", (width, height))
    pixels = img.load()
    mid_y = int(height * 0.45)
    for y in range(height):
        if y <= mid_y:
            t = y / max(mid_y, 1)
            r = int(top[0] + (mid[0] - top[0]) * t)
            g = int(top[1] + (mid[1] - top[1]) * t)
            b = int(top[2] + (mid[2] - top[2]) * t)
        else:
            t = (y - mid_y) / max(height - mid_y, 1)
            r = int(mid[0] + (bot[0] - mid[0]) * t)
            g = int(mid[1] + (bot[1] - mid[1]) * t)
            b = int(mid[2] + (bot[2] - mid[2]) * t)
        for x in range(width):
            pixels[x, y] = (r, g, b)
    return img


def wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        trial = f"{current} {word}".strip()
        bbox = draw.textbbox((0, 0), trial, font=font)
        if bbox[2] - bbox[0] <= max_width or not current:
            current = trial
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def _draw_decorations(overlay: Image.Image, palette: dict[str, Any]) -> None:
    draw = ImageDraw.Draw(overlay)
    accent = palette["accent"]
    soft_circle_1 = (accent[0], accent[1], accent[2], 24)
    soft_circle_2 = (accent[0], accent[1], accent[2], 16)
    draw.ellipse((-120, -120, 420, 420), fill=soft_circle_1)
    draw.ellipse((740, 1460, 1260, 1980), fill=soft_circle_2)


def _draw_header(
    draw: ImageDraw.ImageDraw,
    palette: dict[str, Any],
    badge_text: str,
    slide_idx: int,
    total_slides: int,
) -> None:
    # Keep below TikTok top UI (y >= 175)
    font_badge = load_font(FONT_BOLD_CANDIDATES, 30)
    font_page = load_font(FONT_BOLD_CANDIDATES, 28)

    badge = strip_unsupported_emojis(badge_text).upper()
    bbox = draw.textbbox((0, 0), badge, font=font_badge)
    bw = (bbox[2] - bbox[0]) + 56
    bh = 62
    bx = 76
    by = 185
    draw.rounded_rectangle((bx, by, bx + bw, by + bh), radius=31, fill=palette["badge_bg"])
    draw.text((bx + 28, by + 13), badge, font=font_badge, fill=palette["badge_fg"])

    # Slide pill on the right (inside safe area x <= 960)
    page_label = f"{slide_idx} / {total_slides}"
    pbbox = draw.textbbox((0, 0), page_label, font=font_page)
    pw = (pbbox[2] - pbbox[0]) + 44
    px = 960 - pw
    draw.rounded_rectangle((px, by, px + pw, by + bh), radius=31, fill=palette["pill_bg"])
    draw.text((px + 22, by + 14), page_label, font=font_page, fill=palette["pill_fg"])


def _draw_footer(draw: ImageDraw.ImageDraw, palette: dict[str, Any], channel_name: str, handle: str, swipe_hint: str) -> None:
    # Keep above TikTok bottom caption overlay (y around 1560-1630)
    font_brand = load_font(FONT_BOLD_CANDIDATES, 28)
    font_hint = load_font(FONT_REGULAR_CANDIDATES, 26)
    y_line = 1545
    draw.line((76, y_line, 920, y_line), fill=palette["card_border"], width=2)
    brand_text = strip_unsupported_emojis(f"{channel_name}  •  {handle}")
    draw.text((76, y_line + 20), brand_text, font=font_brand, fill=palette["muted_fg"])
    if swipe_hint:
        hint = strip_unsupported_emojis(swipe_hint)
        draw.text((76, y_line + 62), hint, font=font_hint, fill=palette["accent"])


def render_carousel_slides(
    slides: list[dict[str, Any]],
    output_dir: Path,
    theme: str = "warm_cream",
    badge_text: str = "CHIA SẺ CHO MẸ",
    channel_name: str = "Bảo Long vs Bảo An",
    channel_handle: str = "@conlaken2025",
) -> list[Path]:
    """Render 1-3 vertical 1080x1920 JPEG slides optimized for TikTok Photo Carousel safe zones."""
    output_dir.mkdir(parents=True, exist_ok=True)
    palette = THEMES.get(theme, THEMES["warm_cream"])
    total = len(slides)
    out_paths: list[Path] = []

    W, H = 1080, 1920
    # Leave extra right margin (x <= 915) so TikTok right-side buttons never overlap text
    LEFT_X = 76
    RIGHT_X = 915
    CARD_W = RIGHT_X - LEFT_X

    for idx, slide in enumerate(slides, start=1):
        bg = create_gradient(W, H, palette["bg_top"], palette["bg_mid"], palette["bg_bot"]).convert("RGBA")
        overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        _draw_decorations(overlay, palette)
        draw = ImageDraw.Draw(overlay)

        slide_badge = slide.get("badge") or badge_text
        _draw_header(draw, palette, slide_badge, idx, total)

        stype = slide.get("type", "content")
        if idx == 1 or stype == "cover":
            # Cover slide: centered editorial card with big hook headline
            card_top, card_bot = 340, 1420
            draw.rounded_rectangle(
                (LEFT_X, card_top, RIGHT_X, card_bot),
                radius=44,
                fill=palette["card_bg"],
                outline=palette["card_border"],
                width=3,
            )
            # Accent top bar inside card
            draw.rounded_rectangle(
                (LEFT_X + 52, card_top + 64, LEFT_X + 190, card_top + 76),
                radius=6,
                fill=palette["accent"],
            )

            headline = strip_unsupported_emojis(str(slide.get("headline") or slide.get("title") or ""))
            subheadline = strip_unsupported_emojis(str(slide.get("subheadline") or ""))

            # Auto-fit headline size
            max_tw = CARD_W - 104
            font_h = load_font(FONT_BOLD_CANDIDATES, 70)
            lines = wrap_text(draw, headline, font_h, max_tw)
            if len(lines) > 5:
                font_h = load_font(FONT_BOLD_CANDIDATES, 58)
                lines = wrap_text(draw, headline, font_h, max_tw)

            y = card_top + 135
            for line in lines:
                draw.text((LEFT_X + 52, y), line, font=font_h, fill=palette["title_fg"])
                bbox = draw.textbbox((0, 0), line, font=font_h)
                y += (bbox[3] - bbox[1]) + 26

            y += 32
            draw.line((LEFT_X + 52, y, LEFT_X + 260, y), fill=palette["card_border"], width=3)
            y += 42

            if subheadline:
                font_sub = load_font(FONT_REGULAR_CANDIDATES, 40)
                sub_lines = wrap_text(draw, subheadline, font_sub, max_tw)
                for line in sub_lines:
                    draw.text((LEFT_X + 52, y), line, font=font_sub, fill=palette["muted_fg"])
                    bbox = draw.textbbox((0, 0), line, font=font_sub)
                    y += (bbox[3] - bbox[1]) + 18

            swipe_hint = "Vuốt sang phải để xem tiếp  >>>" if total > 1 else ""
        else:
            # Content or closing slide
            title = strip_unsupported_emojis(str(slide.get("title") or ""))
            points = [strip_unsupported_emojis(str(p)) for p in (slide.get("points") or []) if str(p).strip()]
            question = strip_unsupported_emojis(str(slide.get("question") or ""))

            font_title = load_font(FONT_BOLD_CANDIDATES, 56)
            title_lines = wrap_text(draw, title, font_title, CARD_W)
            y = 300
            for line in title_lines:
                draw.text((LEFT_X, y), line, font=font_title, fill=palette["title_fg"])
                bbox = draw.textbbox((0, 0), line, font=font_title)
                y += (bbox[3] - bbox[1]) + 16
            y += 28

            font_pt_bold = load_font(FONT_BOLD_CANDIDATES, 36)
            font_pt = load_font(FONT_REGULAR_CANDIDATES, 34)
            inner_w = CARD_W - 84

            for pt in points[:4]:
                # Split optional "1. Lead-in: body"
                if ":" in pt and len(pt.split(":", 1)[0]) <= 46:
                    lead, rest = pt.split(":", 1)
                    lead_lines = wrap_text(draw, lead.strip() + ":", font_pt_bold, inner_w)
                    rest_lines = wrap_text(draw, rest.strip(), font_pt, inner_w)
                else:
                    lead_lines = []
                    rest_lines = wrap_text(draw, pt, font_pt, inner_w)

                # Measure card height
                ch = 38
                for l in lead_lines:
                    bb = draw.textbbox((0, 0), l, font=font_pt_bold)
                    ch += (bb[3] - bb[1]) + 12
                for l in rest_lines:
                    bb = draw.textbbox((0, 0), l, font=font_pt)
                    ch += (bb[3] - bb[1]) + 12
                ch += 26

                if y + ch > 1470:
                    break

                draw.rounded_rectangle(
                    (LEFT_X, y, RIGHT_X, y + ch),
                    radius=30,
                    fill=palette["card_bg"],
                    outline=palette["card_border"],
                    width=2,
                )
                # Left vertical accent bar
                draw.rounded_rectangle(
                    (LEFT_X + 18, y + 26, LEFT_X + 28, y + ch - 26),
                    radius=5,
                    fill=palette["accent"],
                )

                ty = y + 28
                for l in lead_lines:
                    draw.text((LEFT_X + 52, ty), l, font=font_pt_bold, fill=palette["accent"])
                    bb = draw.textbbox((0, 0), l, font=font_pt_bold)
                    ty += (bb[3] - bb[1]) + 12
                for l in rest_lines:
                    draw.text((LEFT_X + 52, ty), l, font=font_pt, fill=palette["body_fg"])
                    bb = draw.textbbox((0, 0), l, font=font_pt)
                    ty += (bb[3] - bb[1]) + 12

                y += ch + 26

            if question and y + 180 <= 1510:
                font_q = load_font(FONT_BOLD_CANDIDATES, 35)
                q_lines = wrap_text(draw, question, font_q, inner_w)
                qh = 44
                for l in q_lines:
                    bb = draw.textbbox((0, 0), l, font=font_q)
                    qh += (bb[3] - bb[1]) + 14
                qh += 26
                draw.rounded_rectangle(
                    (LEFT_X, y + 8, RIGHT_X, y + 8 + qh),
                    radius=30,
                    fill=palette["accent_soft"],
                    outline=palette["accent"],
                    width=3,
                )
                qy = y + 36
                for l in q_lines:
                    draw.text((LEFT_X + 42, qy), l, font=font_q, fill=palette["title_fg"])
                    bb = draw.textbbox((0, 0), l, font=font_q)
                    qy += (bb[3] - bb[1]) + 14

            swipe_hint = (
                "Vuốt sang phải để xem tiếp  >>>"
                if idx < total
                else "Bấm LƯU lại và bình luận cùng nhau nhé!"
            )

        _draw_footer(draw, palette, channel_name, channel_handle, swipe_hint)

        final_img = Image.alpha_composite(bg, overlay).convert("RGB")
        out_path = output_dir / f"slide_{idx}.jpg"
        final_img.save(out_path, format="JPEG", quality=93)
        out_paths.append(out_path)

    return out_paths
