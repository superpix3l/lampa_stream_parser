import json
import time
import re
from datetime import datetime, timezone
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

PLATFORMS = {
    "netflix": "netflix",
    "prime": "amazon-prime",
    "disney": "disney",
    "apple": "apple-tv",
    "hbo": "hbo",
    "hulu": "hulu"
}

COUNTRIES = {
    "HU": "hungary",
    "US": "united-states"
}

def parse_flixpatrol_page(html):
    soup = BeautifulSoup(html, "html.parser")
    movies = []
    shows = []

    tables = soup.find_all("table")
    for table in tables:
        section_text = ""
        prev_h = table.find_previous(["h1", "h2", "h3", "h4", "div"])
        if prev_h:
            section_text = prev_h.get_text(" ", strip=True).lower()

        items = []
        for row in table.find_all("tr"):
            links = row.find_all("a", href=True)
            title_link = None
            for a in links:
                href = a["href"]
                if "/title/" in href or "/movie/" in href or "/tv-show/" in href:
                    txt = a.get_text(" ", strip=True)
                    if txt and not txt.isdigit():
                        title_link = a
                        break
            if not title_link:
                continue

            title = title_link.get_text(" ", strip=True)
            row_text = row.get_text(" ", strip=True)
            year_match = re.search(r"\b(19\d{2}|20\d{2})\b", row_text)
            year = year_match.group(1) if year_match else ""

            if not any(x["title"] == title for x in items):
                items.append({"title": title, "year": year})
            if len(items) >= 10:
                break

        if not items:
            continue

        if "movie" in section_text and not movies:
            movies = items
        elif ("tv" in section_text or "show" in section_text or "series" in section_text) and not shows:
            shows = items
        elif not movies:
            movies = items
        elif not shows:
            shows = items

    if not movies and not shows:
        all_links = soup.find_all("a", href=re.compile(r"/title/"))
        seen = []
        for a in all_links:
            txt = a.get_text(" ", strip=True)
            if txt and len(txt) > 1 and not txt.isdigit() and txt not in seen:
                seen.append(txt)
        if seen:
            movies = [{"title": t, "year": ""} for t in seen[:10]]
            shows = [{"title": t, "year": ""} for t in seen[10:20]]

    return {"movie": movies[:10], "tv": shows[:10]}

def main():
    result = {
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "debug": {},
        "charts": {}
    }

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled", "--no-sandbox"]
        )
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            viewport={"width": 1366, "height": 768},
            locale="en-US"
        )
        page = context.new_page()

        for p_key, fp_slug in PLATFORMS.items():
            result["charts"][p_key] = {}
            for c_key, fp_country in COUNTRIES.items():
                target_country = "united-states" if p_key == "hulu" else fp_country
                url = f"https://flixpatrol.com/top10/{fp_slug}/{target_country}/"
                print(f"Fetching {p_key} [{c_key}] -> {url}")
                try:
                    resp = page.goto(url, wait_until="domcontentloaded", timeout=35000)
                    page.wait_for_timeout(4000)
                    html = page.content()
                    status = resp.status if resp else 0
                    parsed = parse_flixpatrol_page(html)
                    result["charts"][p_key][c_key] = parsed
                    title_tag = page.title()
                    result["debug"][f"{p_key}_{c_key}"] = f"HTTP {status} | title='{title_tag[:40]}' | m={len(parsed['movie'])}, tv={len(parsed['tv'])}"
                except Exception as e:
                    print(f"  ERROR: {e}")
                    result["charts"][p_key][c_key] = {"movie": [], "tv": []}
                    result["debug"][f"{p_key}_{c_key}"] = f"ERR: {str(e)[:120]}"
                time.sleep(2.0)

        browser.close()

    with open("top10.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
