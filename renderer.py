"""
Video Generator & High-Retention Growth Layout Engine (v2):
Renders 1080x1920 (9:16 vertical) short-form recruitment Reels with:
- 5 rotating high-contrast color palettes
- 4 switchable Growth Methods (kinetic voiceover reveal, Hinglish flash-cards,
  dark-mode deadline urgency, and eligibility-first hook)
- Progressive row reveal & active row spotlight synced to AI voiceover
- Comment/Save engagement CTA to maximize Reels algorithm distribution
"""

import os
import math
from typing import Dict, Any, List, Optional
from PIL import Image, ImageDraw, ImageFont
import numpy as np
from moviepy import VideoClip

from audio_mixer import generate_voiceover, mix_audio_into_video

PALETTES = [
    {
        "id": "palette_1_red_navy",
        "name": "Red & Navy (Classic Alert)",
        "header_bg": "#0B3C5D",
        "header_text": "#FFFFFF",
        "title_color": "#D32F2F",
        "banner_vac_bg": "#FFEB3B",
        "banner_vac_text": "#0B3C5D",
        "chips_bg": "#0B3C5D",
        "chips_text": "#FFFFFF",
        "table_label_color": "#D32F2F",
        "table_text_color": "#111111",
        "table_border": "#CBD5E1",
        "cta_bg": "#FFEB3B",
        "cta_text": "#B71C1C",
        "progress_color": "#D32F2F",
        "bg_color": "#FFFFFF",
    },
    {
        "id": "palette_2_green_maroon",
        "name": "Green & Maroon (Forest Alert)",
        "header_bg": "#1B5E20",
        "header_text": "#FFFFFF",
        "title_color": "#B71C1C",
        "banner_vac_bg": "#FFEB3B",
        "banner_vac_text": "#1B5E20",
        "chips_bg": "#1B5E20",
        "chips_text": "#FFFFFF",
        "table_label_color": "#1B5E20",
        "table_text_color": "#111111",
        "table_border": "#C8E6C9",
        "cta_bg": "#FFEB3B",
        "cta_text": "#1B5E20",
        "progress_color": "#1B5E20",
        "bg_color": "#FFFFFF",
    },
    {
        "id": "palette_3_royal_blue_orange",
        "name": "Royal Blue & Orange (High Contrast)",
        "header_bg": "#1565C0",
        "header_text": "#FFFFFF",
        "title_color": "#E64A19",
        "banner_vac_bg": "#FFF3E0",
        "banner_vac_text": "#BF360C",
        "chips_bg": "#1565C0",
        "chips_text": "#FFFFFF",
        "table_label_color": "#E64A19",
        "table_text_color": "#111111",
        "table_border": "#BBDEFB",
        "cta_bg": "#FFE082",
        "cta_text": "#BF360C",
        "progress_color": "#E64A19",
        "bg_color": "#FFFFFF",
    },
    {
        "id": "palette_4_teal_purple",
        "name": "Teal & Purple (Modern Alert)",
        "header_bg": "#00796B",
        "header_text": "#FFFFFF",
        "title_color": "#6A1B9A",
        "banner_vac_bg": "#FFECB3",
        "banner_vac_text": "#4A148C",
        "chips_bg": "#6A1B9A",
        "chips_text": "#FFFFFF",
        "table_label_color": "#00796B",
        "table_text_color": "#111111",
        "table_border": "#B2DFDB",
        "cta_bg": "#FFC107",
        "cta_text": "#4A148C",
        "progress_color": "#00796B",
        "bg_color": "#FFFFFF",
    },
    {
        "id": "palette_5_crimson_slate",
        "name": "Crimson & Slate (Authority Alert)",
        "header_bg": "#263238",
        "header_text": "#FFFFFF",
        "title_color": "#C2185B",
        "banner_vac_bg": "#E0F7FA",
        "banner_vac_text": "#006064",
        "chips_bg": "#263238",
        "chips_text": "#FFFFFF",
        "table_label_color": "#C2185B",
        "table_text_color": "#111111",
        "table_border": "#CFD8DC",
        "cta_bg": "#FFEB3B",
        "cta_text": "#C2185B",
        "progress_color": "#00BCD4",
        "bg_color": "#FFFFFF",
    },
]

ASSETS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
FONTS_DIR = os.path.join(ASSETS_DIR, "fonts")
EMBLEMS_DIR = os.path.join(ASSETS_DIR, "emblems")
PHOTOS_DIR = os.path.join(ASSETS_DIR, "stock_photos")
AUDIO_DIR = os.path.join(ASSETS_DIR, "audio")
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")

os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(AUDIO_DIR, exist_ok=True)


def get_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    """Loads bundled or system fonts with graceful cross-platform fallback."""
    bundled_bold = os.path.join(FONTS_DIR, "arialbd.ttf")
    bundled_reg = os.path.join(FONTS_DIR, "arial.ttf")

    font_candidates = (
        [
            bundled_bold,
            "C:/Windows/Fonts/arialbd.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "C:/Windows/Fonts/segoeuib.ttf",
        ]
        if bold
        else [
            bundled_reg,
            "C:/Windows/Fonts/arial.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "C:/Windows/Fonts/segoeui.ttf",
        ]
    )
    for path in font_candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                pass
    return ImageFont.load_default()


def wrap_text(text: str, font: ImageFont.FreeTypeFont, max_width: int, draw: ImageDraw.ImageDraw) -> List[str]:
    words = str(text).split()
    if not words:
        return [""]
    lines = []
    current_line = []
    for word in words:
        test_line = " ".join(current_line + [word])
        bbox = draw.textbbox((0, 0), test_line, font=font)
        if (bbox[2] - bbox[0]) <= max_width:
            current_line.append(word)
        else:
            if current_line:
                lines.append(" ".join(current_line))
                current_line = [word]
            else:
                lines.append(word)
                current_line = []
    if current_line:
        lines.append(" ".join(current_line))
    return lines


def fit_font(draw: ImageDraw.ImageDraw, text: str, max_w: int, start_size: int, min_size: int = 22, bold: bool = True) -> ImageFont.FreeTypeFont:
    for sz in range(start_size, min_size - 1, -2):
        f = get_font(sz, bold=bold)
        bbox = draw.textbbox((0, 0), text, font=f)
        if (bbox[2] - bbox[0]) <= max_w:
            return f
    return get_font(min_size, bold=bold)


def find_emblem_image(exam_data: Dict[str, Any]) -> str:
    org = (exam_data.get("org_short", "") + " " + exam_data.get("org_name", "")).lower()
    mapping = {
        "wbpsc": "wbpsc.png",
        "west bengal": "wbpsc.png",
        "tnmvmd": "tnmvmd.png",
        "tamil nadu": "tnmvmd.png",
        "nabfins": "nabfins.png",
        "itpo": "itpo.png",
    }
    for key, fn in mapping.items():
        if key in org:
            p = os.path.join(EMBLEMS_DIR, fn)
            if os.path.exists(p):
                return p
    default_p = os.path.join(EMBLEMS_DIR, "default_emblem.png")
    return default_p if os.path.exists(default_p) else ""


def find_stock_photo(exam_data: Dict[str, Any]) -> str:
    tag = exam_data.get("profession_tag", "").lower()
    title = exam_data.get("title", "").lower()

    if "surveyor" in tag or "survey" in title:
        p = os.path.join(PHOTOS_DIR, "surveyor.jpg")
    elif "apprentice" in tag or "automobile" in tag or "motor" in title:
        p = os.path.join(PHOTOS_DIR, "automobile_technician.jpg")
    elif "cso" in tag or "banking" in tag or "bank" in title or "exim" in title or "officer" in tag:
        p = os.path.join(PHOTOS_DIR, "cso_field_officer.jpg")
    elif "police" in tag or "constable" in tag or "ssc" in title or "defense" in tag or "upsc" in title:
        p = os.path.join(PHOTOS_DIR, "defense_police.jpg")
    elif "railway" in tag or "rrb" in tag or "station" in title or "ntpc" in title:
        p = os.path.join(PHOTOS_DIR, "railway_officer.jpg")
    elif "steno" in tag or "assistant" in tag or "itpo" in title:
        p = os.path.join(PHOTOS_DIR, "office_assistant.jpg")
    else:
        p = os.path.join(PHOTOS_DIR, "default_job.jpg")

    return p if os.path.exists(p) else ""


def _cta_copy(cta_mode: str, last_date: str) -> tuple:
    if cta_mode == "comment_apply":
        return ('COMMENT "APPLY" FOR DIRECT LINK', f"SAVE THIS REEL • LAST DATE: {last_date[:22]}")
    if cta_mode == "save_and_comment":
        return ('COMMENT "LINK" & SAVE NOW!', f"DEADLINE ALERT: {last_date[:26]}")
    if cta_mode == "comment_pdf":
        return ('COMMENT "PDF" FOR OFFICIAL NOTICE', f"FOLLOW FOR DAILY GOVT ALERTS • {last_date[:18]}")
    return ('COMMENT "LINK" FOR APPLY URL', f"SAVE BEFORE LAST DATE: {last_date[:22]}")


def _draw_top_hook_header(draw: ImageDraw.ImageDraw, exam_data: Dict[str, Any], palette: Dict[str, str], method_name: str, t: float, dark_mode: bool):
    canvas_w = 1080
    header_h = 135
    pulse = 0.5 + 0.5 * math.sin(t * 6.0)

    if dark_mode:
        bar_bg = "#DC2626" if pulse > 0.45 else "#B91C1C"
        draw.rectangle([0, 0, canvas_w, header_h], fill=bar_bg)
        last_date = exam_data.get("table", {}).get("Application Last Date", "SOON")
        hook_txt = f"CLOSING SOON: {last_date[:26].upper()}"
        f_hook = fit_font(draw, hook_txt, 980, 48, 30, bold=True)
        draw.text((canvas_w // 2, 46), "BREAKING GOVT JOB ALERT", fill="#FACC15", font=get_font(34, bold=True), anchor="mm")
        draw.text((canvas_w // 2, 98), hook_txt, fill="#FFFFFF", font=f_hook, anchor="mm")
        return

    # Clean, high-impact Job Alert header without mobile phone artifacts
    draw.rectangle([0, 0, canvas_w, header_h], fill=palette["header_bg"])
    if method_name == "eligibility_hook_table":
        qual = exam_data.get("table", {}).get("Qualification", "GRADUATE / 12TH").split(",")[0][:22].upper()
        top_txt = f"{qual} PASS? DON'T MISS THIS!"
    elif t < 3.2:
        top_txt = "BREAKING GOVT JOB ALERT 2026"
    else:
        top_txt = "DAILY GOVT JOB & EXAM ALERTS"

    f_top = fit_font(draw, top_txt, 980, 48, 30, bold=True)
    badge_color = "#FFEB3B" if pulse > 0.5 else "#FFFFFF"
    draw.text((canvas_w // 2, 52), top_txt, fill=badge_color, font=f_top, anchor="mm")
    sub = f"{exam_data.get('org_short', 'GOVT').upper()} OFFICIAL RECRUITMENT UPDATE"
    draw.text((canvas_w // 2, 102), sub, fill="#E2E8F0", font=get_font(26, bold=True), anchor="mm")


def _draw_flash_card_frame(exam_data: Dict[str, Any], palette: Dict[str, str], t: float, duration_sec: float, stock_zoom: float) -> Image.Image:
    """Method 2: High-velocity kinetic flash-cards (one huge visual beat every ~3.2s)."""
    canvas_w, canvas_h = 1080, 1920
    img = Image.new("RGB", (canvas_w, canvas_h), "#0B1120")
    draw = ImageDraw.Draw(img)

    table = exam_data.get("table", {})
    progress = t / max(0.1, duration_sec)
    last_date = table.get("Application Last Date", "Soon")

    # Top brand header
    _draw_top_hook_header(draw, exam_data, palette, "flash_cards_hinglish", t, dark_mode=False)

    # Upper visual box (150 to 520)
    stock_path = find_stock_photo(exam_data)
    if stock_path and os.path.exists(stock_path):
        stk = Image.open(stock_path).convert("RGB")
        cw, ch = int(stk.width / stock_zoom), int(stk.height / stock_zoom)
        cx, cy = (stk.width - cw) // 2, (stk.height - ch) // 2
        resized = stk.crop((cx, cy, cx + cw, cy + ch)).resize((1000, 360), Image.Resampling.LANCZOS)
        img.paste(resized, (40, 155))
        draw.rounded_rectangle([40, 155, 1040, 515], radius=18, outline="#FACC15", width=5)

    # Determine which flash card phase we are in (0..4)
    phase = min(4, int((t / max(0.1, duration_sec)) * 5))
    cards = [
        ("BIG RECRUITMENT ALERT", exam_data.get("vacancy_callout", "MULTIPLE POSTS"), f"Post: {table.get('Post Name', 'Govt Post')[:48]}", "#FACC15", "#0B1120"),
        ("SALARY & PAY SCALE", str(table.get("Salary / Pay") or table.get("Stipend / Pay") or "Govt Pay Matrix"), f"Organization: {exam_data.get('org_name', '')[:45]}", "#22C55E", "#052E16"),
        ("WHO CAN APPLY?", str(table.get("Qualification", "Check Notice"))[:60], f"Age Limit: {table.get('Age Limit', '18-35 Years')}", "#38BDF8", "#082F49"),
        ("APPLY BEFORE DEADLINE", f"Last Date: {last_date}", f"Selection: {table.get('Selection Process', 'Exam & Verification')[:52]}", "#FB7185", "#4C0519"),
        ("COMMENT 'APPLY' NOW!", exam_data.get("title", "GOVT JOB 2026"), f"Job Location: {table.get('Job Location', 'Across India')}", "#FDE047", "#1E1B4B"),
    ]

    kicker, big_val, sub_val, card_bg, card_fg = cards[phase]

    # Giant Center Flash Card (550 to 1320)
    draw.rounded_rectangle([40, 550, 1040, 1320], radius=32, fill=card_bg, outline="#FFFFFF", width=5)
    draw.text((540, 650), kicker, fill=card_fg, font=fit_font(draw, kicker, 920, 48, 30), anchor="mm")
    draw.line((120, 710, 960, 710), fill=card_fg, width=4)

    lines = wrap_text(big_val, get_font(68, bold=True), 900, draw)
    if len(lines) > 3:
        lines = wrap_text(big_val, get_font(52, bold=True), 900, draw)
        f_big = get_font(52, bold=True)
        lh = 66
    else:
        f_big = get_font(68, bold=True)
        lh = 84
    start_y = 920 - (len(lines) * lh) // 2
    for idx, ln in enumerate(lines[:4]):
        draw.text((540, start_y + idx * lh), ln, fill=card_fg, font=f_big, anchor="mm")

    sub_lines = wrap_text(sub_val, get_font(36, bold=True), 900, draw)
    for idx, ln in enumerate(sub_lines[:2]):
        draw.text((540, 1185 + idx * 46), ln, fill=card_fg, font=get_font(36, bold=True), anchor="mm")

    # Compact Key-Facts Strip (1350 to 1710)
    draw.rounded_rectangle([40, 1350, 1040, 1710], radius=20, fill="#1E293B", outline="#475569", width=3)
    summary_items = [
        ("Vacancies", table.get("Total Vacancies", "-")),
        ("Qualification", table.get("Qualification", "-")),
        ("Last Date", last_date),
        ("Location", table.get("Job Location", "India")),
    ]
    for i, (k, v) in enumerate(summary_items):
        ry = 1380 + i * 80
        draw.text((70, ry + 20), f"{k}:", fill="#FACC15", font=get_font(30, bold=True), anchor="lm")
        v_short = str(v)[:40]
        draw.text((310, ry + 20), v_short, fill="#F8FAFC", font=get_font(29, bold=False), anchor="lm")

    # Bottom CTA + Progress
    cta_top, cta_bot = _cta_copy("comment_apply", last_date)
    draw.rectangle([0, 1745, canvas_w, 1895], fill="#FACC15")
    draw.text((540, 1795), cta_top, fill="#991B1B", font=get_font(44, bold=True), anchor="mm")
    draw.text((540, 1852), cta_bot, fill="#0F172A", font=get_font(32, bold=True), anchor="mm")
    pw = int(canvas_w * min(1.0, max(0.0, progress)))
    if pw > 0:
        draw.rectangle([0, 1906, pw, 1920], fill="#22C55E")
    return img


def render_base_layout(
    exam_data: Dict[str, Any],
    palette: Dict[str, str],
    stock_zoom: float = 1.0,
    shine_offset: float = -1.0,
    progress: float = 0.0,
    t: float = 0.0,
    duration_sec: float = 18.0,
    method_name: str = "kinetic_voiceover_reveal",
    cta_mode: str = "comment_link",
    is_poster: bool = False,
) -> Image.Image:
    """
    Renders a single 1080x1920 frame using the active growth strategy.
    """
    if method_name == "flash_cards_hinglish" and not is_poster:
        return _draw_flash_card_frame(exam_data, palette, t, duration_sec, stock_zoom)

    dark_mode = method_name == "dark_urgency_countdown"
    canvas_w, canvas_h = 1080, 1920
    bg = "#0F172A" if dark_mode else palette["bg_color"]
    img = Image.new("RGB", (canvas_w, canvas_h), bg)
    draw = ImageDraw.Draw(img)

    # 1. TOP HOOK HEADER (0 to 135)
    _draw_top_hook_header(draw, exam_data, palette, method_name, t, dark_mode=dark_mode)

    # 2. SPLIT VISUAL SECTION (145 to 535)
    split_y, split_h = 145, 390
    box_border_color = "#FACC15" if dark_mode else palette["header_bg"]

    left_x1, left_y1, left_x2, left_y2 = 35, split_y, 445, split_y + split_h
    draw.rounded_rectangle([left_x1, left_y1, left_x2, left_y2], radius=16, fill="#FFFFFF", outline=box_border_color, width=4)

    emblem_path = find_emblem_image(exam_data)
    if emblem_path and os.path.exists(emblem_path):
        emb_img = Image.open(emblem_path).convert("RGBA")
        emb_img.thumbnail(((left_x2 - left_x1) - 20, split_h - 36), Image.Resampling.LANCZOS)
        ox = left_x1 + ((left_x2 - left_x1) - emb_img.width) // 2
        oy = left_y1 + (split_h - emb_img.height) // 2 - 12
        img.paste(emb_img, (ox, oy), emb_img)
        # Stamp specific organization short badge cleanly at bottom of emblem box
        org_badge = (exam_data.get("org_short") or "GOVT").upper()[:14]
        f_badge = fit_font(draw, org_badge, 360, 32, 20, bold=True)
        draw.rounded_rectangle([left_x1 + 35, left_y2 - 52, left_x2 - 35, left_y2 - 10], radius=10, fill=palette["header_bg"])
        draw.text(((left_x1 + left_x2) // 2, left_y2 - 31), org_badge, fill="#FFFFFF", font=f_badge, anchor="mm")

    right_x1, right_y1, right_x2, right_y2 = 455, split_y, 1045, split_y + split_h
    stock_path = find_stock_photo(exam_data)
    if stock_path and os.path.exists(stock_path):
        stk_img = Image.open(stock_path).convert("RGB")
        tw, th = right_x2 - right_x1, split_h
        cw, ch = int(stk_img.width / stock_zoom), int(stk_img.height / stock_zoom)
        cx, cy = (stk_img.width - cw) // 2, (stk_img.height - ch) // 2
        resized = stk_img.crop((cx, cy, cx + cw, cy + ch)).resize((tw, th), Image.Resampling.LANCZOS)
        mask = Image.new("L", (tw, th), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, tw, th], radius=16, fill=255)
        img.paste(resized, (right_x1, right_y1), mask)
        draw.rounded_rectangle([right_x1, right_y1, right_x2, right_y2], radius=16, outline=box_border_color, width=4)

    # 3. CALLOUT BANNER SECTION (545 to 770)
    banner_y = 545
    recruitment_title = exam_data.get("title", "GOVERNMENT EXAM RECRUITMENT 2026")
    title_bg = "#1E293B" if dark_mode else "#FFFFFF"
    title_fg = "#F8FAFC" if dark_mode else palette["title_color"]
    draw.rectangle([0, banner_y, canvas_w, banner_y + 70], fill=title_bg)
    f_title = fit_font(draw, recruitment_title, 1010, 42, 26, bold=True)
    draw.text((canvas_w // 2, banner_y + 35), recruitment_title, fill=title_fg, font=f_title, anchor="mm")

    vac_y, vac_h = banner_y + 70, 100
    vac_text = exam_data.get("vacancy_callout", "MULTIPLE VACANCIES")
    vac_bg = "#FACC15" if dark_mode else palette["banner_vac_bg"]
    vac_fg = "#0F172A" if dark_mode else palette["banner_vac_text"]
    draw.rectangle([0, vac_y, canvas_w, vac_y + vac_h], fill=vac_bg)

    if 0.0 <= shine_offset <= 1.0:
        shine_x = int(shine_offset * (canvas_w + 300) - 150)
        shine_overlay = Image.new("RGBA", (140, vac_h), (255, 255, 255, 110))
        img.paste(shine_overlay, (shine_x, vac_y), shine_overlay)

    f_vac = fit_font(draw, vac_text, 1000, 62, 34, bold=True)
    draw.text((canvas_w // 2, vac_y + vac_h // 2), vac_text, fill=vac_fg, font=f_vac, anchor="mm")

    chips_y, chips_h = vac_y + vac_h, 55
    chips_text = exam_data.get("highlights", "10th / Diploma / Graduate | Apply Online")
    chips_bg = "#EF4444" if dark_mode else palette["chips_bg"]
    draw.rectangle([0, chips_y, canvas_w, chips_y + chips_h], fill=chips_bg)
    f_chips = fit_font(draw, chips_text, 1010, 34, 22, bold=True)
    draw.text((canvas_w // 2, chips_y + chips_h // 2), chips_text, fill="#FFFFFF", font=f_chips, anchor="mm")

    # 4. DETAILED SPECIFICATION TABLE WITH PROGRESSIVE REVEAL + ACTIVE SPOTLIGHT (780 to 1735)
    table_top, table_bottom = 780, 1735
    table_left, table_right = 35, 1045
    col_divider_x = 410

    border_col = "#475569" if dark_mode else "#78909C"
    draw.rectangle([table_left, table_top, table_right, table_bottom], outline=border_col, width=3)
    draw.line((col_divider_x, table_top, col_divider_x, table_bottom), fill=border_col, width=3)

    specs = exam_data.get("table", {})
    row_keys = list(specs.keys())
    num_rows = max(1, len(row_keys))
    row_height = (table_bottom - table_top) / num_rows

    font_label = get_font(31, bold=True)
    font_value = get_font(30, bold=False)

    # Reveal rows progressively over the first 60% of the video (all visible on posters)
    reveal_window = max(1.0, duration_sec * 0.58)
    visible_rows = num_rows if is_poster else max(2, min(num_rows, int((t / reveal_window) * num_rows) + 2))
    # Active spotlight row cycles smoothly down the table
    spotlight_idx = -1 if is_poster else min(num_rows - 1, int((t / max(1.0, duration_sec * 0.85)) * num_rows))

    for i, key in enumerate(row_keys):
        ry1 = int(table_top + i * row_height)
        ry2 = int(table_top + (i + 1) * row_height) if i < num_rows - 1 else table_bottom
        if i > 0:
            draw.line((table_left, ry1, table_right, ry1), fill=border_col, width=2)

        if i >= visible_rows:
            continue

        is_spot = (i == spotlight_idx)
        if dark_mode:
            if is_spot:
                draw.rectangle([table_left + 3, ry1 + 2, table_right - 2, ry2 - 1], fill="#1E293B")
            elif i % 2 == 1:
                draw.rectangle([table_left + 3, ry1 + 2, table_right - 2, ry2 - 1], fill="#131C31")
        else:
            if is_spot:
                draw.rectangle([table_left + 3, ry1 + 2, col_divider_x - 1, ry2 - 1], fill="#FEF9C3")
                draw.rectangle([col_divider_x + 3, ry1 + 2, table_right - 2, ry2 - 1], fill="#FEFCE8")
            elif i % 2 == 1:
                draw.rectangle([table_left + 3, ry1 + 2, col_divider_x - 1, ry2 - 1], fill="#F8FAFC")
                draw.rectangle([col_divider_x + 3, ry1 + 2, table_right - 2, ry2 - 1], fill="#FAFAFA")

        lbl_color = "#FACC15" if dark_mode else palette["table_label_color"]
        val_color = "#F8FAFC" if dark_mode else palette["table_text_color"]

        label_lines = wrap_text(key, font_label, col_divider_x - table_left - 25, draw)[:2]
        start_lbl_y = ry1 + max(4, (row_height - len(label_lines) * 35) // 2)
        for line_idx, line in enumerate(label_lines):
            draw.text((table_left + 15, start_lbl_y + line_idx * 35), line, fill=lbl_color, font=font_label)

        val_text = f"•  {specs[key]}"
        val_lines = wrap_text(val_text, font_value, table_right - col_divider_x - 30, draw)[:2]
        start_val_y = ry1 + max(4, (row_height - len(val_lines) * 35) // 2)
        for line_idx, line in enumerate(val_lines):
            draw.text((col_divider_x + 18, start_val_y + line_idx * 35), line, fill=val_color, font=font_value)

    # 5. BOTTOM ENGAGEMENT CTA BANNER (1745 to 1895)
    cta_y, cta_h = 1745, 150
    last_date = str(specs.get("Application Last Date", "Check Notification"))
    cta_main, cta_sub = _cta_copy(cta_mode, last_date)

    # Flash CTA slightly in the final 35% of the reel
    cta_flash = (not is_poster) and (progress > 0.65) and (int(t * 3) % 2 == 0)
    cta_bg = "#FACC15" if (dark_mode or cta_flash) else palette["cta_bg"]
    cta_fg = "#991B1B" if cta_flash else palette["cta_text"]
    draw.rectangle([0, cta_y, canvas_w, cta_y + cta_h], fill=cta_bg)

    f_cta_main = fit_font(draw, cta_main, 1010, 44, 28, bold=True)
    f_cta_sub = fit_font(draw, cta_sub, 1010, 32, 22, bold=True)
    draw.text((canvas_w // 2, cta_y + 46), cta_main, fill=cta_fg, font=f_cta_main, anchor="mm")
    draw.text((canvas_w // 2, cta_y + 106), cta_sub, fill="#0B3C5D", font=f_cta_sub, anchor="mm")

    # 6. DYNAMIC PROGRESS BAR (1906 to 1920)
    progress_w = int(canvas_w * min(1.0, max(0.0, progress)))
    if progress_w > 0:
        pcol = "#FACC15" if dark_mode else palette["progress_color"]
        draw.rectangle([0, 1906, progress_w, 1920], fill=pcol)

    return img


def render_preview_poster(
    exam_data: Dict[str, Any],
    palette_idx: int = 0,
    output_filename: str = None,
    method_name: str = "kinetic_voiceover_reveal",
    cta_mode: str = "comment_link",
) -> str:
    palette = PALETTES[palette_idx % len(PALETTES)]
    poster = render_base_layout(
        exam_data,
        palette,
        stock_zoom=1.03,
        progress=0.4,
        method_name=method_name,
        cta_mode=cta_mode,
        is_poster=True,
    )
    if not output_filename:
        output_filename = f"poster_{exam_data.get('id', 'exam')}_{palette['id']}.jpg"
    path = os.path.join(OUTPUT_DIR, output_filename)
    poster.save(path, quality=95)
    print(f"[Renderer] Saved preview poster -> {path}")
    return path


def render_exam_video(
    exam_data: Dict[str, Any],
    palette_idx: int = 0,
    duration_sec: float = 18.0,
    fps: int = 30,
    output_filename: str = None,
    method_cfg: Optional[Dict[str, Any]] = None,
    method_name: str = "kinetic_voiceover_reveal",
) -> str:
    """
    Renders 1080x1920 9:16 short-form MP4 video with AI voiceover,
    kinetic animations, and -18dB background audio.
    """
    cfg = method_cfg or {}
    voice = cfg.get("voice", "en-IN-PrabhatNeural")
    voice_rate = cfg.get("voice_rate", "+14%")
    language = cfg.get("language", "en")
    cta_mode = cfg.get("cta_mode", "comment_link")

    palette = PALETTES[palette_idx % len(PALETTES)]
    if not output_filename:
        output_filename = f"short_{exam_data.get('id', 'exam')}_{palette['id']}.mp4"
    temp_video_path = os.path.join(OUTPUT_DIR, f"temp_{output_filename}")
    final_video_path = os.path.join(OUTPUT_DIR, output_filename)
    vo_path = os.path.join(AUDIO_DIR, f"vo_{exam_data.get('id', 'exam')}.mp3")

    # Generate voiceover first so video duration matches spoken narration cleanly
    voiceover_file, vo_dur = generate_voiceover(
        exam_data=exam_data,
        output_path=vo_path,
        method_name=method_name,
        voice=voice,
        rate=voice_rate,
        language=language,
    )
    actual_duration = max(duration_sec, vo_dur + 0.8) if vo_dur > 0 else duration_sec

    print(f"[Renderer] Rendering '{exam_data['title']}' | Method='{method_name}' | Palette='{palette['name']}' ({actual_duration:.1f}s @ {fps}fps)")

    def make_frame(t):
        progress = t / actual_duration
        stock_zoom = 1.0 + 0.08 * math.sin(progress * math.pi)
        cycle_t = (t % 4.0) / 1.2
        shine_offset = cycle_t if cycle_t <= 1.0 else -1.0

        pil_frame = render_base_layout(
            exam_data=exam_data,
            palette=palette,
            stock_zoom=stock_zoom,
            shine_offset=shine_offset,
            progress=progress,
            t=t,
            duration_sec=actual_duration,
            method_name=method_name,
            cta_mode=cta_mode,
            is_poster=False,
        )
        return np.array(pil_frame)

    clip = VideoClip(make_frame, duration=actual_duration)
    clip.write_videofile(
        temp_video_path,
        fps=fps,
        codec="libx264",
        preset="fast",
        ffmpeg_params=["-pix_fmt", "yuv420p"],
        threads=4,
        logger=None,
    )
    clip.close()

    mix_audio_into_video(
        video_path=temp_video_path,
        output_path=final_video_path,
        target_db=-18.0,
        voiceover_path=voiceover_file,
    )

    for tmp in (temp_video_path, voiceover_file):
        if tmp and os.path.exists(tmp):
            try:
                os.remove(tmp)
            except Exception:
                pass

    print(f"[Renderer] Finished short video: {final_video_path}")
    return final_video_path


if __name__ == "__main__":
    from scraper import load_mock_exams
    exams = load_mock_exams()
    if exams:
        render_preview_poster(exams[0], palette_idx=0)
        render_exam_video(exams[0], palette_idx=0, duration_sec=6.0, fps=24)
