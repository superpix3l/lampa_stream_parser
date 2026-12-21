import json
import time
import urllib.request
import re
from datetime import datetime, timezone
from bs4 import BeautifulSoup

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

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9"
}

def fetch_html(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=25) as resp:
        return resp.read().decode("utf-8", errors="ignore")

def parse_flixpatrol_page(html):
    soup = BeautifulSoup(html, "html.parser")
    movies = []
    shows = []

    tables = soup.find_all("table")
    for table in tables:
        # Ищем заголовок над таблицей или внутри неё, чтобы понять тип (Movies vs TV Shows)
        section_text = ""
        prev_h = table.find_previous(["h2", "h3", "h4"])
        if prev_h:
            section_text = prev_h.get_text(" ", strip=True).lower()

        items = []
        for row in table.find_all("tr"):
            link = row.find("a", href=re.compile(r"^/title/"))
            if not link:
                continue
            title = link.get_text(" ", strip=True)
            if not title:
                continue
            # Извлекаем год, если он указан в скобках или соседней ячейке
            row_text = row.get_text(" ", strip=True)
            year_match = re.search(r"\b(19\d{2}|20\d{2})\b", row_text)
            year = year_match.group(1) if year_match else ""
            if not any(x["title"] == title for x in items):
                items.append({"title": title, "year": year})
            if len(items) >= 10:
                break

        if not items:
            continue

        if "movie" in section_text:
            if not movies:
                movies = items
        elif "tv" in section_text or "show" in section_text or "series" in section_text:
            if not shows:
                shows = items
        else:
            # На страницах FlixPatrol первая таблица всегда Movies, вторая — TV Shows
            if not movies:
                movies = items
            elif not shows:
                shows = items

    return {"movie": movies[:10], "tv": shows[:10]}

def main():
    result = {
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "charts": {}
    }

    for p_key, fp_slug in PLATFORMS.items():
        result["charts"][p_key] = {}
        for c_key, fp_country in COUNTRIES.items():
            # Для Hulu в Венгрии берем американский чарт, так как сервис работает только в США
            target_country = "united-states" if p_key == "hulu" else fp_country
            url = f"https://flixpatrol.com/top10/{fp_slug}/{target_country}/"
            print(f"Fetching {p_key} [{c_key}] -> {url}")
            try:
                html = fetch_html(url)
                parsed = parse_flixpatrol_page(html)
                result["charts"][p_key][c_key] = parsed
                print(f"  OK: movies={len(parsed['movie'])}, tv={len(parsed['tv'])}")
            except Exception as e:
                print(f"  ERROR: {e}")
                result["charts"][p_key][c_key] = {"movie": [], "tv": []}
            time.sleep(1.5)

    with open("top10.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
