"""
Weekly Autonomous Channel Observer & Growth Optimizer:
Observes Facebook Page Reels performance every week via Meta Graph API.
- If the active method is generating views & growing: KEEPS method & settings untouched.
- If views are zero / below threshold / declining: AUTOMATICALLY SWITCHES to the next
  growth method in data/strategy_config.json (no questions asked) and logs the decision.
"""

import os
import sys
import json
import datetime
import argparse
from typing import Dict, Any, List, Optional
import requests
from dotenv import load_dotenv

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

load_dotenv()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
STRATEGY_FILE = os.path.join(DATA_DIR, "strategy_config.json")
GROWTH_HISTORY_FILE = os.path.join(DATA_DIR, "growth_history.json")

META_PAGE_ID = os.getenv("META_PAGE_ID", "")
META_PAGE_ACCESS_TOKEN = os.getenv("META_PAGE_ACCESS_TOKEN", "")
META_GRAPH_API_VERSION = os.getenv("META_GRAPH_API_VERSION", "v19.0")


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


def fetch_weekly_reel_metrics(lookback_days: int = 7) -> Dict[str, Any]:
    """
    Pulls Facebook Page follower count and published Reel views/likes/comments
    for the current 7-day window and previous 7-day window.
    """
    if not META_PAGE_ID or not META_PAGE_ACCESS_TOKEN:
        return {"ok": False, "error": "missing_credentials"}

    try:
        page_resp = requests.get(
            f"https://graph.facebook.com/{META_GRAPH_API_VERSION}/{META_PAGE_ID}",
            params={"fields": "id,name,followers_count,fan_count", "access_token": META_PAGE_ACCESS_TOKEN},
            timeout=15,
        )
        page_data = page_resp.json()
        if page_resp.status_code != 200 or "id" not in page_data:
            err = page_data.get("error", {})
            return {"ok": False, "error": err.get("message", page_resp.text), "code": err.get("code")}

        reels_resp = requests.get(
            f"https://graph.facebook.com/{META_GRAPH_API_VERSION}/{META_PAGE_ID}/video_reels",
            params={
                "fields": "id,description,created_time,status,views,likes.summary(true),comments.summary(true)",
                "limit": 50,
                "access_token": META_PAGE_ACCESS_TOKEN,
            },
            timeout=20,
        )
        reels_data = reels_resp.json()
        if reels_resp.status_code != 200:
            err = reels_data.get("error", {})
            return {"ok": False, "error": err.get("message", reels_resp.text), "code": err.get("code")}

        now_utc = datetime.datetime.now(datetime.timezone.utc)
        cur_start = now_utc - datetime.timedelta(days=lookback_days)
        prev_start = now_utc - datetime.timedelta(days=lookback_days * 2)

        cur_reels: List[Dict[str, Any]] = []
        prev_reels: List[Dict[str, Any]] = []

        for r in reels_data.get("data", []):
            created_str = r.get("created_time")
            if not created_str:
                continue
            try:
                created_dt = datetime.datetime.fromisoformat(created_str.replace("Z", "+00:00"))
            except Exception:
                continue

            views = int(r.get("views") or 0)
            if views == 0:
                # Fallback query to video insights if views field omitted
                try:
                    ins = requests.get(
                        f"https://graph.facebook.com/{META_GRAPH_API_VERSION}/{r['id']}/video_insights",
                        params={"metric": "total_video_views", "access_token": META_PAGE_ACCESS_TOKEN},
                        timeout=10,
                    ).json()
                    for m in ins.get("data", []):
                        if m.get("name") == "total_video_views" and m.get("values"):
                            views = int(m["values"][0].get("value") or 0)
                except Exception:
                    pass

            likes = int((r.get("likes") or {}).get("summary", {}).get("total_count", 0))
            comments = int((r.get("comments") or {}).get("summary", {}).get("total_count", 0))

            item = {"id": r.get("id"), "views": views, "likes": likes, "comments": comments}
            if created_dt >= cur_start:
                cur_reels.append(item)
            elif created_dt >= prev_start:
                prev_reels.append(item)

        cur_views = sum(x["views"] for x in cur_reels)
        prev_views = sum(x["views"] for x in prev_reels)
        cur_avg = round(cur_views / len(cur_reels), 1) if cur_reels else 0.0
        prev_avg = round(prev_views / len(prev_reels), 1) if prev_reels else 0.0
        cur_eng = sum(x["likes"] + x["comments"] for x in cur_reels)

        wow_pct = round(((cur_avg - prev_avg) / prev_avg) * 100.0, 1) if prev_avg > 0 else (100.0 if cur_avg > 0 else 0.0)

        return {
            "ok": True,
            "page_name": page_data.get("name"),
            "followers": int(page_data.get("followers_count") or page_data.get("fan_count") or 0),
            "reels_count": len(cur_reels),
            "total_views": cur_views,
            "avg_views": cur_avg,
            "prev_reels_count": len(prev_reels),
            "prev_avg_views": prev_avg,
            "wow_growth_pct": wow_pct,
            "total_engagement": cur_eng,
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}


def evaluate_and_optimize(simulate_avg_views: Optional[float] = None, dry_run: bool = False) -> Dict[str, Any]:
    """Evaluates weekly metrics and either KEEPS the working method or SWITCHES automatically."""
    strategy = load_json(STRATEGY_FILE, {})
    if not strategy:
        raise RuntimeError(f"Missing {STRATEGY_FILE}")

    active_method = strategy["active_method"]
    method_order = strategy["method_order"]
    eval_cfg = strategy.get("evaluation", {})
    lookback_days = int(eval_cfg.get("lookback_days", 7))
    min_avg_views = float(eval_cfg.get("min_avg_views_to_keep", 300))
    min_wow_pct = float(eval_cfg.get("min_wow_growth_pct", 0.0))

    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()

    if simulate_avg_views is not None:
        metrics = {
            "ok": True,
            "page_name": "SIMULATED_PAGE",
            "followers": 100,
            "reels_count": 14,
            "total_views": int(simulate_avg_views * 14),
            "avg_views": float(simulate_avg_views),
            "prev_reels_count": 14,
            "prev_avg_views": 100.0,
            "wow_growth_pct": round(((simulate_avg_views - 100.0) / 100.0) * 100.0, 1),
            "total_engagement": int(simulate_avg_views * 0.5),
        }
    else:
        metrics = fetch_weekly_reel_metrics(lookback_days=lookback_days)

    print("=" * 75)
    print("  WEEKLY AUTONOMOUS CHANNEL OBSERVER & GROWTH OPTIMIZER")
    print(f"  Active Method: {active_method}")
    print("=" * 75)

    if not metrics.get("ok"):
        decision_record = {
            "timestamp": now_iso,
            "active_method": active_method,
            "decision": "TOKEN_BLOCKED",
            "reason": f"Cannot observe Facebook Page metrics: {metrics.get('error')}",
            "metrics": metrics,
        }
        print(f"  [BLOCKED] {decision_record['reason']}")
        print("  -> Keeping active method unchanged until META_PAGE_ACCESS_TOKEN is refreshed.")
    else:
        reels_count = metrics["reels_count"]
        avg_views = metrics["avg_views"]
        wow_pct = metrics["wow_growth_pct"]

        print(f"  Page       : {metrics['page_name']} (Followers: {metrics['followers']})")
        print(f"  Last {lookback_days}d    : {reels_count} reels | Total Views: {metrics['total_views']} | Avg Views/Reel: {avg_views}")
        print(f"  WoW Growth : {wow_pct:+.1f}% | Engagement (Likes+Comments): {metrics['total_engagement']}")

        is_working = (reels_count > 0) and (avg_views >= min_avg_views) and (wow_pct >= min_wow_pct or avg_views >= min_avg_views * 2)

        if is_working:
            decision = "KEEP"
            new_method = active_method
            eval_cfg["consecutive_keeps"] = int(eval_cfg.get("consecutive_keeps", 0)) + 1
            reason = (
                f"Method '{active_method}' is performing well (Avg {avg_views} views/reel >= {min_avg_views}, "
                f"WoW {wow_pct:+.1f}%). Keeping method & settings untouched."
            )
            print(f"\n  [DECISION: KEEP] {reason}")
        else:
            decision = "SWITCH_METHOD"
            idx = method_order.index(active_method) if active_method in method_order else 0
            new_method = method_order[(idx + 1) % len(method_order)]
            strategy["active_method"] = new_method
            eval_cfg["consecutive_keeps"] = 0
            if reels_count == 0:
                reason = f"0 reels published in the last {lookback_days} days. Rotating to '{new_method}'."
            elif avg_views < min_avg_views:
                reason = (
                    f"Low views under '{active_method}' (Avg {avg_views} < {min_avg_views} target). "
                    f"Auto-switching to '{new_method}' ({strategy['methods'][new_method]['label']})."
                )
            else:
                reason = (
                    f"Views declining under '{active_method}' (WoW {wow_pct:+.1f}%). "
                    f"Auto-switching to '{new_method}'."
                )
            print(f"\n  [DECISION: SWITCH_METHOD] {reason}")

        eval_cfg["last_evaluated_at"] = now_iso
        eval_cfg["last_decision"] = decision
        strategy["evaluation"] = eval_cfg

        decision_record = {
            "timestamp": now_iso,
            "previous_method": active_method,
            "new_method": new_method,
            "decision": decision,
            "reason": reason,
            "metrics": metrics,
        }

        if not dry_run:
            save_json(STRATEGY_FILE, strategy)

    history = load_json(GROWTH_HISTORY_FILE, [])
    history.append(decision_record)
    if not dry_run:
        save_json(GROWTH_HISTORY_FILE, history[-52:])

    step_summary = os.getenv("GITHUB_STEP_SUMMARY")
    if step_summary:
        with open(step_summary, "a", encoding="utf-8") as sf:
            sf.write(f"## Weekly Growth Optimizer Report\n\n- **Decision:** `{decision_record['decision']}`\n- **Reason:** {decision_record['reason']}\n")

    print("=" * 75 + "\n")
    return decision_record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Weekly Facebook Reels Growth Observer & Auto-Switcher")
    parser.add_argument("--dry-run", action="store_true", help="Evaluate without writing strategy_config.json")
    parser.add_argument("--simulate-avg-views", type=float, default=None, help="Simulate average views/reel for testing")
    args = parser.parse_args()

    evaluate_and_optimize(simulate_avg_views=args.simulate_avg_views, dry_run=args.dry_run)
