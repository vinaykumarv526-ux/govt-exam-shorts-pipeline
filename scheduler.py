"""
Multi-Platform Social Media Scheduler (v2 - Facebook Reels Focus + Token Health Guard):
Publishes & schedules 9:16 vertical Reels to Facebook Pages via Meta Graph API,
formats high-retention Reels captions, and prevents silent authentication failures.
"""

import os
import sys
import time
import json
import datetime
from typing import Dict, Any, Tuple
import requests
from dotenv import load_dotenv

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

load_dotenv()

META_PAGE_ID = os.getenv("META_PAGE_ID", "")
META_PAGE_ACCESS_TOKEN = os.getenv("META_PAGE_ACCESS_TOKEN", "")
META_GRAPH_API_VERSION = os.getenv("META_GRAPH_API_VERSION", "v19.0")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TOKEN_HEALTH_FILE = os.path.join(BASE_DIR, "data", "token_health.json")


def check_meta_token_health() -> Dict[str, Any]:
    """Validates Meta Page Access Token against Graph API and saves health status."""
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    if not META_PAGE_ID or not META_PAGE_ACCESS_TOKEN:
        res = {"valid": False, "reason": "missing_credentials", "checked_at": now_iso}
    else:
        try:
            url = f"https://graph.facebook.com/{META_GRAPH_API_VERSION}/{META_PAGE_ID}"
            r = requests.get(
                url,
                params={"fields": "id,name,followers_count", "access_token": META_PAGE_ACCESS_TOKEN},
                timeout=15,
            )
            data = r.json()
            if r.status_code == 200 and "id" in data:
                res = {
                    "valid": True,
                    "page_id": data.get("id"),
                    "page_name": data.get("name"),
                    "followers_count": data.get("followers_count", 0),
                    "checked_at": now_iso,
                }
            else:
                err = data.get("error", {})
                res = {
                    "valid": False,
                    "code": err.get("code"),
                    "subcode": err.get("error_subcode"),
                    "reason": err.get("message", r.text),
                    "checked_at": now_iso,
                }
        except Exception as e:
            res = {"valid": False, "reason": str(e), "checked_at": now_iso}

    os.makedirs(os.path.dirname(TOKEN_HEALTH_FILE), exist_ok=True)
    with open(TOKEN_HEALTH_FILE, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2)
    return res


def generate_social_metadata(exam_data: Dict[str, Any], scheduled_dt: datetime.datetime = None) -> Dict[str, Any]:
    """Formats high-engagement Facebook Reels hook caption, specs, and CTA."""
    raw_title = exam_data.get("title", "Government Job Recruitment 2026")
    vac = exam_data.get("vacancy_callout", "Latest Vacancies")
    org = exam_data.get("org_short", "Govt Exam")
    specs = exam_data.get("table", {})

    salary = specs.get("Salary / Pay") or specs.get("Stipend / Pay") or "As per Govt Rules"
    qual = specs.get("Qualification", "Check Notice")
    last_date = specs.get("Application Last Date", "Soon")
    notif_url = exam_data.get("notification_url", "https://www.freejobalert.com/latest-notifications/")
    apply_url = exam_data.get("apply_url", notif_url)

    yt_title = f"{org}: {vac} | Last Date {last_date[:15]}"
    if len(yt_title) > 95:
        yt_title = f"{org} Recruitment 2026 | {vac[:45]}"

    specs_lines = "\n".join([f"📌 {k}: {v}" for k, v in specs.items()])

    # First 2 lines are critical on Facebook Reels before "...more"
    description = f"""🚨 {raw_title} — {vac}!
💰 Salary: {salary} | 🎓 {qual[:45]} | ⏳ Last Date: {last_date}

👇 Comment "LINK" if you want the direct apply link!
📌 SAVE this reel before the deadline closes!

📋 FULL DETAILS:
{specs_lines}

🔗 OFFICIAL LINKS:
👉 Apply / Details: {apply_url}
👉 Official Notice: {notif_url}

#GovtJobs #SarkariNaukri #JobAlert #FreeJobAlert #{org.replace(' ', '')} #GovtJobs2026 #ReelsIndia #FYP
"""

    tags = exam_data.get("tags", ["GovtJobs", "JobAlert", "SarkariResult"])
    base_tags = ["GovtJobs", "SarkariNaukri", "JobAlert", "EmploymentNews", org]
    all_tags = list(dict.fromkeys(tags + base_tags))

    return {
        "title": yt_title,
        "description": description.strip(),
        "tags": all_tags,
        "scheduled_time": scheduled_dt or (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=2)),
    }


def upload_to_facebook_reels(
    video_path: str,
    metadata: Dict[str, Any],
    dry_run: bool = False,
) -> Dict[str, Any]:
    """
    Publishes / schedules vertical video reels to Facebook Pages via Meta Graph API v19.0.
    """
    print(f"\n[Meta Publisher] Preparing Facebook Reel: {os.path.basename(video_path)}")

    if dry_run or not META_PAGE_ID or not META_PAGE_ACCESS_TOKEN:
        print("  [DRY RUN / SIMULATION MODE] (META_PAGE_ID or META_PAGE_ACCESS_TOKEN not set)")
        sim_id = f"fb_reel_{int(time.time())}"
        return {
            "status": "simulated",
            "platform": "Facebook Reels",
            "video_id": sim_id,
            "url": f"https://facebook.com/reel/{sim_id}",
            "scheduled_time": metadata["scheduled_time"].isoformat(),
        }

    # Ensure scheduled time meets Meta constraints (>= 10 min in future, <= 30 days)
    now_ts = int(time.time())
    target_ts = int(metadata["scheduled_time"].timestamp())
    if target_ts < now_ts + 660:
        target_ts = now_ts + 900  # minimum 15 min buffer

    init_url = f"https://graph.facebook.com/{META_GRAPH_API_VERSION}/{META_PAGE_ID}/video_reels"
    init_resp = requests.post(
        init_url,
        data={"upload_phase": "start", "access_token": META_PAGE_ACCESS_TOKEN},
        timeout=30,
    )
    init_data = init_resp.json()
    if "video_id" not in init_data:
        raise RuntimeError(f"Meta Reels start failed: {init_data}")

    video_id = init_data["video_id"]
    upload_url = init_data.get("upload_url", f"https://rupload.facebook.com/video-reels/{video_id}")

    file_size = os.path.getsize(video_path)
    with open(video_path, "rb") as vf:
        headers = {
            "Authorization": f"OAuth {META_PAGE_ACCESS_TOKEN}",
            "offset": "0",
            "file_size": str(file_size),
            "Content-Type": "application/octet-stream",
        }
        upload_resp = requests.post(upload_url, data=vf, headers=headers, timeout=120)
        if upload_resp.status_code not in (200, 201):
            raise RuntimeError(f"Meta binary upload failed ({upload_resp.status_code}): {upload_resp.text}")

    finish_params = {
        "upload_phase": "finish",
        "access_token": META_PAGE_ACCESS_TOKEN,
        "video_id": video_id,
        "video_state": "SCHEDULED",
        "scheduled_publish_time": target_ts,
        "description": metadata["description"],
    }
    finish_resp = requests.post(init_url, data=finish_params, timeout=30)
    finish_data = finish_resp.json()
    if not finish_data.get("success", False):
        raise RuntimeError(f"Meta finish failed: {finish_data}")

    reel_url = f"https://facebook.com/reel/{video_id}"
    print(f"  ✓ Successfully scheduled Facebook Reel! ID: {video_id} -> {reel_url}")

    return {
        "status": "scheduled",
        "platform": "Facebook Reels",
        "video_id": video_id,
        "url": reel_url,
        "scheduled_time": datetime.datetime.fromtimestamp(target_ts, tz=datetime.timezone.utc).isoformat(),
    }


def publish_exam_short(
    video_path: str,
    exam_data: Dict[str, Any],
    scheduled_dt: datetime.datetime = None,
    platforms: Tuple[str, ...] = ("facebook",),
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Coordinates upload and returns audit summary (Facebook Reels default)."""
    meta = generate_social_metadata(exam_data, scheduled_dt)
    results = {}

    if "facebook" in platforms:
        try:
            results["facebook"] = upload_to_facebook_reels(video_path, meta, dry_run=dry_run)
        except Exception as e:
            print(f"  [Meta Publisher ERROR] {e}")
            results["facebook"] = {"status": "error", "error": str(e)}

    return results


if __name__ == "__main__":
    from scraper import load_mock_exams
    health = check_meta_token_health()
    print("Meta Token Health:", json.dumps(health, indent=2))
    exams = load_mock_exams()
    if exams:
        sample_meta = generate_social_metadata(exams[0])
        print("\nCaption Preview:\n", sample_meta["description"][:320], "...")
