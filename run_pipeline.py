"""
Autonomous Government Exam Shorts Pipeline Runner (v2 - Strategy-Driven & Deduplicated):
- Reads active growth method & posting cadence from data/strategy_config.json
- Scrapes live non-expired recruitment alerts (via --source auto)
- Deduplicates against data/posted_history.json (never double-posts or double-books slots)
- Renders 1080x1920 voiceover-synced Reels using the active Growth Method
- Validates Meta token health and fails loudly if live publishing fails
"""

import os
import sys
import json
import time
import datetime
import argparse
from typing import List, Dict, Any

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

from scraper import fetch_notifications
from renderer import render_exam_video, render_preview_poster, PALETTES
from audio_mixer import ensure_background_track
from scheduler import publish_exam_short, check_meta_token_health

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
DATA_DIR = os.path.join(BASE_DIR, "data")
STATE_FILE = os.path.join(DATA_DIR, "pipeline_state.json")
STRATEGY_FILE = os.path.join(DATA_DIR, "strategy_config.json")
POSTED_HISTORY_FILE = os.path.join(DATA_DIR, "posted_history.json")


def load_json(path: str, default: Any) -> Any:
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return default


def save_json(path: str, data: Any):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def calculate_open_slots(days: int, slot_hours_ist: List[str], booked_slots_utc: List[str]) -> List[datetime.datetime]:
    """
    Generates upcoming IST peak slots for the next `days` days (including remaining slots today + upcoming days),
    skipping any slots already booked in posted_history.json.
    """
    ist_tz = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    now_ist = now_utc.astimezone(ist_tz)

    booked_set = set()
    for s in booked_slots_utc:
        try:
            dt = datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
            booked_set.add(dt.strftime("%Y-%m-%dT%H:%M"))
        except Exception:
            pass

    open_slots: List[datetime.datetime] = []
    for day_offset in range(0, days + 1):
        target_date = now_ist.date() + datetime.timedelta(days=day_offset)
        for hm in slot_hours_ist:
            h, m = map(int, hm.split(":"))
            slot_ist = datetime.datetime(
                year=target_date.year,
                month=target_date.month,
                day=target_date.day,
                hour=h,
                minute=m,
                tzinfo=ist_tz,
            )
            slot_utc = slot_ist.astimezone(datetime.timezone.utc)
            # Meta requires >= 15 min in the future
            if slot_utc < now_utc + datetime.timedelta(minutes=20):
                continue
            key = slot_utc.strftime("%Y-%m-%dT%H:%M")
            if key not in booked_set:
                open_slots.append(slot_utc)

    return open_slots


def run_pipeline(
    source: str = "auto",
    limit: int = None,
    days: int = 2,
    slots_per_day: int = None,
    duration: float = None,
    fps: int = None,
    posters_only: bool = False,
    schedule: bool = True,
    dry_run: bool = True,
    platforms: List[str] = None,
):
    if platforms is None:
        platforms = ["facebook"]

    strategy_cfg = load_json(STRATEGY_FILE, {})
    active_method = strategy_cfg.get("active_method", "kinetic_voiceover_reveal")
    method_cfg = strategy_cfg.get("methods", {}).get(active_method, {})

    effective_slots_per_day = slots_per_day or method_cfg.get("slots_per_day", 2)
    slot_hours_ist = method_cfg.get("slot_hours_ist", ["10:00", "19:30"])[:effective_slots_per_day]
    effective_duration = duration or method_cfg.get("duration", 18.0)
    effective_fps = fps or method_cfg.get("fps", 30)

    history = load_json(POSTED_HISTORY_FILE, {"posted_ids": [], "scheduled_slots_utc": [], "posts": []})
    open_slots = calculate_open_slots(days=max(1, days), slot_hours_ist=slot_hours_ist, booked_slots_utc=history.get("scheduled_slots_utc", []))

    target_count = limit if limit is not None else min(len(open_slots), max(1, days * effective_slots_per_day))
    if not dry_run and schedule and target_count == 0:
        print("=" * 75)
        print("  ALL UPCOMING SLOTS FOR THE NEXT 2 DAYS ARE ALREADY SCHEDULED.")
        print("  Skipping duplicate video generation & upload.")
        print("=" * 75)
        return

    if target_count == 0:
        target_count = max(1, effective_slots_per_day)

    print("=" * 75)
    print("  GOVT EXAM SHORTS AUTONOMOUS GROWTH PIPELINE (v2)")
    print(f"  Active Method : {active_method} ({method_cfg.get('label', '')})")
    print(f"  Ingestion     : source={source} | target_videos={target_count} | days={days}")
    print(f"  Video Spec    : duration={effective_duration}s | fps={effective_fps} | dry_run={dry_run}")
    print("=" * 75)

    # Pre-flight token health check in live publish mode
    if not dry_run and schedule and "facebook" in platforms:
        health = check_meta_token_health()
        if not health.get("valid"):
            msg = (
                f"[CRITICAL AUTH FAILURE] Meta Page Access Token is INVALID or EXPIRED!\n"
                f"  Details: {health.get('reason')}\n"
                f"  Action : Refresh META_PAGE_ACCESS_TOKEN in GitHub Repository Secrets."
            )
            print("\n" + "!" * 75)
            print(msg)
            print("!" * 75 + "\n")
            step_summary = os.getenv("GITHUB_STEP_SUMMARY")
            if step_summary:
                with open(step_summary, "a", encoding="utf-8") as sf:
                    sf.write(f"## ❌ Meta Token Invalid\n\n`{health.get('reason')}`\n\nPlease update `META_PAGE_ACCESS_TOKEN` in Repository Secrets.\n")
            sys.exit(1)
        else:
            print(f"[Auth OK] Connected to Facebook Page: '{health.get('page_name')}' (Followers: {health.get('followers_count')})")

    print("\n[Step 1/4] Preparing audio assets...")
    bg_audio = ensure_background_track()
    print(f"  • Background beat: {os.path.basename(bg_audio)}")

    print("\n[Step 2/4] Fetching fresh, non-expired Government Exam alerts...")
    exams = fetch_notifications(source=source, limit=target_count, exclude_posted=True)
    if not exams:
        print("[Error] No notifications available to process.")
        return
    print(f"  • Selected {len(exams)} top-ranked alert(s) for rendering.")

    state = load_json(STATE_FILE, {"last_palette_index": -1, "total_videos_rendered": 0})
    start_palette = (state.get("last_palette_index", -1) + 1) % len(PALETTES)

    manifest = []
    success_uploads = 0
    failed_uploads = 0

    print(f"\n[Step 3/4] Rendering 9:16 Reels (Method: {active_method})...")
    for i, exam in enumerate(exams):
        palette_idx = (start_palette + i) % len(PALETTES)
        palette = PALETTES[palette_idx]

        slot_utc = (
            open_slots[i]
            if i < len(open_slots)
            else (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=2 + i * 4))
        )
        ist_time_str = slot_utc.astimezone(datetime.timezone(datetime.timedelta(hours=5, minutes=30))).strftime("%d %b %Y, %I:%M %p IST")

        print("-" * 65)
        print(f"  Job {i + 1}/{len(exams)}: {exam['title']}")
        print(f"  • Palette  : #{palette_idx + 1} '{palette['name']}'")
        print(f"  • Vacancy  : {exam.get('vacancy_callout')}")
        print(f"  • Slot     : {ist_time_str}")

        poster_path = render_preview_poster(
            exam,
            palette_idx=palette_idx,
            method_name=active_method,
            cta_mode=method_cfg.get("cta_mode", "comment_link"),
        )

        video_path = None
        if not posters_only:
            video_path = render_exam_video(
                exam_data=exam,
                palette_idx=palette_idx,
                duration_sec=effective_duration,
                fps=effective_fps,
                method_cfg=method_cfg,
                method_name=active_method,
            )

        publish_results = None
        if schedule and video_path:
            publish_results = publish_exam_short(
                video_path=video_path,
                exam_data=exam,
                scheduled_dt=slot_utc,
                platforms=tuple(platforms),
                dry_run=dry_run,
            )
            fb_res = publish_results.get("facebook", {})
            fb_status = fb_res.get("status")
            if fb_status == "scheduled":
                success_uploads += 1
                if exam.get("id") and exam["id"] not in history["posted_ids"]:
                    history["posted_ids"].append(exam["id"])
                history["scheduled_slots_utc"].append(slot_utc.strftime("%Y-%m-%dT%H:%M"))
                history["posts"].append({
                    "exam_id": exam.get("id"),
                    "title": exam.get("title"),
                    "video_id": fb_res.get("video_id"),
                    "method": active_method,
                    "scheduled_time_utc": fb_res.get("scheduled_time"),
                })
            elif fb_status == "error":
                failed_uploads += 1

        manifest.append({
            "exam_id": exam.get("id"),
            "title": exam.get("title"),
            "method": active_method,
            "palette": palette["name"],
            "poster": poster_path,
            "video": video_path,
            "scheduled_time_utc": slot_utc.isoformat(),
            "scheduled_time_ist": ist_time_str,
            "publish_results": publish_results,
        })

    # Trim history lists cleanly
    history["posted_ids"] = history["posted_ids"][-200:]
    history["scheduled_slots_utc"] = history["scheduled_slots_utc"][-100:]
    history["posts"] = history["posts"][-200:]
    if not dry_run:
        save_json(POSTED_HISTORY_FILE, history)

    state["last_palette_index"] = (start_palette + len(exams) - 1) % len(PALETTES)
    state["total_videos_rendered"] = state.get("total_videos_rendered", 0) + len(exams)
    state["active_method"] = active_method
    save_json(STATE_FILE, state)

    summary_path = os.path.join(OUTPUT_DIR, f"pipeline_summary_{int(time.time())}.json")
    save_json(summary_path, manifest)

    print("\n" + "=" * 75)
    print(f"  PIPELINE COMPLETE | Processed: {len(manifest)} | Live Uploaded: {success_uploads} | Failed: {failed_uploads}")
    print(f"  Execution Summary: {summary_path}")
    print("=" * 75 + "\n")

    if not dry_run and schedule and failed_uploads > 0 and success_uploads == 0:
        print("[ERROR] All live uploads failed! Failing workflow loudly so issues are never hidden.")
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        description="Autonomous Govt Exam 9:16 Reels Growth Pipeline",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--source", choices=["auto", "mock", "live"], default="auto", help="Notification data source")
    parser.add_argument("--limit", type=int, default=None, help="Override number of videos to process")
    parser.add_argument("--days", type=int, default=2, help="Number of days ahead to fill slots")
    parser.add_argument("--slots-per-day", type=int, default=None, help="Override slots per day from strategy_config.json")
    parser.add_argument("--duration", type=float, default=None, help="Override duration from strategy_config.json")
    parser.add_argument("--fps", type=int, default=None, help="Override FPS from strategy_config.json")
    parser.add_argument("--posters-only", action="store_true", help="Only render posters")
    parser.add_argument("--schedule", action="store_true", default=True, help="Schedule to Facebook Reels")
    parser.add_argument("--live-publish", action="store_true", help="Execute live API uploads")
    parser.add_argument("--platforms", nargs="+", choices=["facebook"], default=["facebook"], help="Target platform (Facebook Reels only)")

    args = parser.parse_args()
    run_pipeline(
        source=args.source,
        limit=args.limit,
        days=args.days,
        slots_per_day=args.slots_per_day,
        duration=args.duration,
        fps=args.fps,
        posters_only=args.posters_only,
        schedule=args.schedule,
        dry_run=not args.live_publish,
        platforms=args.platforms,
    )


if __name__ == "__main__":
    main()
