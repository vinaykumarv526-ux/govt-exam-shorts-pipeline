"""
Government Exam Notification Scraper (v2 - Live Detail Extraction & Viral Ranking):
Fetches live recruitment notifications from FreeJobAlert latest-notifications tables,
extracts full article specifications (Salary, Age Limit, Dates, Selection Process, Official Links),
filters out expired or already-posted jobs, and ranks alerts by viral student demand.
"""

import os
import re
import json
import time
import datetime
from typing import List, Dict, Any, Optional, Set
import requests
from bs4 import BeautifulSoup

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
SCRAPED_DIR = os.path.join(DATA_DIR, "scraped")
MOCK_FILE = os.path.join(DATA_DIR, "mock_exams.json")
POSTED_HISTORY_FILE = os.path.join(DATA_DIR, "posted_history.json")

os.makedirs(SCRAPED_DIR, exist_ok=True)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/125.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}


def clean_text(text: Optional[str]) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def load_posted_ids() -> Set[str]:
    """Loads previously posted exam IDs/URLs to prevent duplicate uploads."""
    if os.path.exists(POSTED_HISTORY_FILE):
        try:
            with open(POSTED_HISTORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return set(data.get("posted_ids", []))
        except Exception:
            pass
    return set()


def load_mock_exams() -> List[Dict[str, Any]]:
    """Loads curated fallback exam notifications."""
    if os.path.exists(MOCK_FILE):
        with open(MOCK_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def parse_date_flexible(date_str: str) -> Optional[datetime.date]:
    """Parses common Indian job portal date formats (DD-MM-YYYY, DD/MM/YYYY, DD Mon YYYY)."""
    if not date_str:
        return None
    s = clean_text(date_str)
    m = re.search(r"(\d{1,2})[-/](\d{1,2})[-/](\d{4})", s)
    if m:
        try:
            return datetime.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        except ValueError:
            pass
    for fmt in ("%d %B %Y", "%d %b %Y"):
        m2 = re.search(r"(\d{1,2}\s+[A-Za-z]+\s+\d{4})", s)
        if m2:
            try:
                return datetime.datetime.strptime(m2.group(1), fmt).date()
            except ValueError:
                pass
    return None


def infer_profession_tag(text: str) -> str:
    """Maps recruitment title/board to a visual scene category."""
    t = text.lower()
    if any(k in t for k in ["police", "constable", "cisf", "bsf", "crpf", "nda", "army", "navy", "air force", "defence"]):
        return "defense_police"
    if any(k in t for k in ["railway", "rrb", "ntpc", "loco", "metro", "train"]):
        return "railway_officer"
    if any(k in t for k in ["bank", "sbi", "ibps", "rbi", "nabard", "exim", "nabfins", "rnsb", "gic", "lic"]):
        return "cso_field_officer"
    if any(k in t for k in ["survey", "civil", "engineer", "je ", "ae ", "pwd"]):
        return "surveyor"
    if any(k in t for k in ["apprentice", "iti", "fitter", "mechanic", "motor", "technician", "diploma"]):
        return "automobile_technician"
    return "office_assistant"


def score_viral_potential(exam: Dict[str, Any]) -> int:
    """
    Scores jobs for high student Reels engagement:
    - High vacancies
    - Pan-India high-demand boards (SSC, UPSC, RRB, SBI, IBPS, Police, Railway, Bank)
    - Accessible qualifications (10th, 12th, Any Graduate, Diploma)
    """
    score = 0
    title_blob = (exam.get("title", "") + " " + exam.get("org_name", "") + " " + exam.get("highlights", "")).lower()
    vac_str = exam.get("vacancy_callout", "")
    num_m = re.search(r"(\d[\d,]*)", vac_str)
    if num_m:
        try:
            n = int(num_m.group(1).replace(",", ""))
            if n >= 1000:
                score += 60
            elif n >= 100:
                score += 40
            elif n >= 20:
                score += 25
            elif n >= 5:
                score += 10
            else:
                score -= 10
        except ValueError:
            pass

    high_demand_orgs = ["ssc", "upsc", "rrb", "railway", "sbi", "ibps", "rbi", "police", "constable", "exim", "lic", "isro", "drdo", "army", "navy"]
    if any(k in title_blob for k in high_demand_orgs):
        score += 35

    broad_quals = ["10th", "12th", "any graduate", "graduate", "diploma", "iti", "b.tech", "b.e"]
    if any(k in title_blob for k in broad_quals):
        score += 25

    if "m.phil" in title_blob or "ph.d" in title_blob:
        score -= 15

    return score


def extract_article_details(article_url: str) -> Dict[str, Any]:
    """Fetches a FreeJobAlert article page and parses structured recruitment details."""
    details: Dict[str, Any] = {}
    if not article_url or "freejobalert.com" not in article_url:
        return details

    try:
        r = requests.get(article_url, headers=HEADERS, timeout=10)
        if r.status_code != 200:
            return details
        soup = BeautifulSoup(r.text, "html.parser")

        kv: Dict[str, str] = {}
        apply_link = ""
        pdf_link = ""

        for table in soup.find_all("table"):
            for tr in table.find_all("tr"):
                cols = [clean_text(c.get_text(" ")) for c in tr.find_all(["th", "td"])]
                if len(cols) >= 2 and cols[0] and cols[1]:
                    k_low = cols[0].lower()
                    kv[k_low] = cols[1]
                    a = tr.find("a", href=True)
                    if a:
                        href = a["href"]
                        if "apply" in k_low and not apply_link and href.startswith("http"):
                            apply_link = href
                        if ("notification" in k_low or "pdf" in k_low) and not pdf_link and href.startswith("http"):
                            pdf_link = href

        for k_low, val in kv.items():
            if "company" in k_low or "organization" in k_low or "board" in k_low:
                details.setdefault("org_name", val[:60])
            elif "post name" in k_low:
                details.setdefault("post_name", val[:75])
            elif "total vacanc" in k_low:
                details.setdefault("vacancies", val[:45])
            elif "qualification" in k_low:
                details.setdefault("qualification", val[:85])
            elif "age limit" in k_low or "age" == k_low:
                details.setdefault("age_limit", val[:65])
            elif "salary" in k_low or "pay" in k_low or "stipend" in k_low:
                details.setdefault("salary", val[:65])
            elif "start date" in k_low or "starting date" in k_low:
                details.setdefault("start_date", val[:40])
            elif "revised application last date" in k_low or "last date" in k_low:
                details["last_date"] = val[:40]
            elif "selection" in k_low:
                details.setdefault("selection", val[:75])
            elif "location" in k_low:
                details.setdefault("location", val[:50])
            elif "application mode" in k_low:
                details.setdefault("mode", val[:35])

        if apply_link:
            details["apply_url"] = apply_link
        if pdf_link:
            details["notification_url"] = pdf_link
    except Exception:
        pass
    return details


def scrape_freejobalert_latest(limit: int = 12, exclude_posted: bool = True) -> List[Dict[str, Any]]:
    """
    Scrapes live alerts from FreeJobAlert's Latest Notifications hub, enriches top candidates
    from their article pages, filters out expired/already-posted jobs, and ranks by viral potential.
    """
    url = "https://www.freejobalert.com/latest-notifications/"
    print(f"[Scraper] Connecting to live portal: {url}")
    candidates: List[Dict[str, Any]] = []
    seen_urls: Set[str] = set()
    posted_ids = load_posted_ids() if exclude_posted else set()
    today = datetime.date.today()

    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        if resp.status_code != 200:
            print(f"[Scraper] Portal returned status {resp.status_code}")
            return []

        soup = BeautifulSoup(resp.text, "html.parser")
        for table in soup.find_all("table"):
            rows = table.find_all("tr")
            if len(rows) < 2:
                continue
            header_cells = [clean_text(c.get_text(" ")).lower() for c in rows[0].find_all(["th", "td"])]
            if "recruitment board" not in " ".join(header_cells) and "exam / post name" not in " ".join(header_cells):
                continue

            for row in rows[1:]:
                cols = row.find_all(["td", "th"])
                if len(cols) < 6:
                    continue
                post_date = clean_text(cols[0].get_text(" "))
                board = clean_text(cols[1].get_text(" "))
                post_raw = clean_text(cols[2].get_text(" "))
                qual = clean_text(cols[3].get_text(" "))
                last_date_str = clean_text(cols[5].get_text(" "))

                link_elem = row.find("a", href=True)
                article_url = link_elem["href"] if link_elem else ""
                if not article_url or article_url in seen_urls:
                    continue
                seen_urls.add(article_url)

                parsed_ld = parse_date_flexible(last_date_str)
                if parsed_ld and parsed_ld < today:
                    continue

                slug = article_url.rstrip("/").split("/")[-1]
                job_id = re.sub(r"[^a-zA-Z0-9_]", "_", slug[:48].lower())
                if job_id in posted_ids:
                    continue

                vac_match = re.search(r"(\d[\d,]*)\s*Posts?", post_raw, re.IGNORECASE)
                vac_num = vac_match.group(1) if vac_match else ""
                vac_callout = f"{vac_num} {board.upper()} POSTS" if vac_num else f"{board.upper()} RECRUITMENT"
                clean_post = re.sub(r"[–-]\s*\d[\d,]*\s*Posts?", "", post_raw, flags=re.IGNORECASE).strip()

                year = today.year
                title_year = str(year + 1) if f"{year + 1}" in post_raw or f"{year + 1}" in last_date_str else str(year)
                title = f"{board.upper()} {clean_post.upper()[:28]} {title_year}".strip()
                if len(title) > 54:
                    title = f"{board.upper()} RECRUITMENT {title_year}"

                candidates.append({
                    "id": job_id,
                    "article_url": article_url,
                    "post_date": post_date,
                    "board": board,
                    "clean_post": clean_post,
                    "vac_num": vac_num,
                    "qual": qual or "Check Notification",
                    "last_date": last_date_str or "Check Website",
                    "title": title,
                    "vacancy_callout": vac_callout[:42],
                    "org_name": board,
                    "org_short": board[:14],
                    "highlights": f"{(qual or 'Graduate')[:24]} | Last Date: {last_date_str[:12]} | Online",
                    "profession_tag": infer_profession_tag(f"{board} {clean_post}"),
                })

        if not candidates:
            print("[Scraper] No non-expired unposted live entries found.")
            return []

        candidates.sort(key=score_viral_potential, reverse=True)
        selected = candidates[:max(limit * 2, 10)]
        enriched: List[Dict[str, Any]] = []

        for c in selected:
            art = extract_article_details(c["article_url"])
            vac_display = art.get("vacancies") or (f"{c['vac_num']} Posts" if c["vac_num"] else "Multiple Posts")
            qual_display = art.get("qualification") or c["qual"]
            salary_display = art.get("salary") or "As per Govt Pay Matrix / Rules"
            age_display = art.get("age_limit") or "18–35 Years (Relaxation Applicable)"
            last_date_display = art.get("last_date") or c["last_date"]
            start_date_display = art.get("start_date") or (c["post_date"] or "Ongoing")
            selection_display = art.get("selection") or "Written Exam / Interview & Document Verification"
            location_display = art.get("location") or "Across India"
            mode_display = art.get("mode") or "Online"

            raw_q = qual_display.split(",")[0].strip()
            if len(raw_q) > 26:
                raw_q = raw_q[:26].rsplit(" ", 1)[0]
            short_qual = raw_q or "Check Notice"
            short_ld = last_date_display.split("(")[0].strip()[:15]
            highlights = f"{short_qual} | Last Date: {short_ld} | Apply Online"

            exam_obj = {
                "id": c["id"],
                "title": c["title"],
                "org_name": art.get("org_name") or c["org_name"],
                "org_short": c["org_short"],
                "vacancy_callout": c["vacancy_callout"],
                "highlights": highlights,
                "table": {
                    "Post Name": art.get("post_name") or c["clean_post"][:70],
                    "Total Vacancies": vac_display,
                    "Qualification": qual_display,
                    "Salary / Pay": salary_display,
                    "Age Limit": age_display,
                    "Application Start Date": start_date_display,
                    "Application Last Date": last_date_display,
                    "Selection Process": selection_display,
                    "Application Mode": mode_display,
                    "Job Location": location_display,
                },
                "notification_url": art.get("notification_url") or c["article_url"],
                "apply_url": art.get("apply_url") or c["article_url"],
                "profession_tag": c["profession_tag"],
                "viral_score": score_viral_potential(c),
                "tags": [
                    re.sub(r"[^A-Za-z0-9]", "", c["org_short"]) or "GovtExam",
                    "GovtJobs",
                    "SarkariNaukri",
                    "JobAlert",
                    "FreeJobAlert",
                    "Reels",
                ],
            }
            enriched.append(exam_obj)
            if len(enriched) >= limit:
                break

        print(f"[Scraper] Extracted and enriched {len(enriched)} fresh live job alerts.")
        return enriched

    except Exception as e:
        print(f"[Scraper Error] Live scrape failed ({e}).")
        return []


def fetch_notifications(source: str = "auto", limit: int = 4, exclude_posted: bool = True) -> List[Dict[str, Any]]:
    """
    Primary ingestion dispatcher:
    - 'mock': Returns curated mock dataset.
    - 'live': Scrapes live FreeJobAlert notifications only.
    - 'auto': Attempts live scrape first, falls back to mock if offline/unavailable.
    """
    if source == "mock":
        print("[Scraper] Using curated mock exam dataset.")
        return load_mock_exams()[:limit]

    scraped = scrape_freejobalert_latest(limit=limit, exclude_posted=exclude_posted)

    if not scraped and source == "auto":
        print("[Scraper] Live scrape yielded 0 fresh items; trying without posted-history filter...")
        scraped = scrape_freejobalert_latest(limit=limit, exclude_posted=False)

    if not scraped:
        print("[Scraper] Falling back to pre-packaged diverse exam alerts.")
        scraped = load_mock_exams()

    cache_path = os.path.join(SCRAPED_DIR, f"scraped_alerts_{int(time.time())}.json")
    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump(scraped, f, indent=2, ensure_ascii=False)
    print(f"[Scraper] Saved {len(scraped)} notification(s) to cache -> {cache_path}")

    return scraped[:limit]


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Scrape latest Govt Exam notifications.")
    parser.add_argument("--source", choices=["auto", "live", "mock"], default="auto", help="Data source")
    parser.add_argument("--limit", type=int, default=4, help="Max notifications to fetch")
    args = parser.parse_args()

    exams = fetch_notifications(source=args.source, limit=args.limit)
    print(f"\n--- Extracted {len(exams)} Exam Alert(s) ---")
    for idx, ex in enumerate(exams, 1):
        print(f"{idx}. {ex['title']} | {ex['vacancy_callout']} | Salary: {ex['table'].get('Salary / Pay')} | Last Date: {ex['table'].get('Application Last Date')}")
