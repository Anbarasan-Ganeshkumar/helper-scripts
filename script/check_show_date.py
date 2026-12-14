#!/usr/bin/env python3
"""Check BookMyShow for a venue/date opening up and notify via Telegram."""
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

VENUES = [
    {"code": "RAKK", "name": "Rakki Cinemas: OMR, Kelambakkam", "slug": "rakki-cinemas-omr-kelambakkam"},
    {"code": "INTO", "name": "INOX The Marina Mall, OMR", "slug": "inox-the-marina-mall-omr"},
]
REGION_CODE = os.environ.get("REGION_CODE", "CHEN")
# Matches "Dune: Part Three" / "Dune Part 3" but not "Dune: Part Two".
MOVIE_PATTERN = re.compile(os.environ.get("MOVIE_PATTERN", r"dune.*(three|\b3\b)"), re.IGNORECASE)
# Days after today to check, in addition to today.
CHECK_DAYS = int(os.environ.get("CHECK_DAYS", "5"))
TODAY = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
TODAY_CODE = TODAY.strftime("%Y%m%d")
BMS_TOKEN = os.environ.get("BMS_TOKEN", "26x3aab5x746514b3b7b")

BMS_URL = "https://in.bookmyshow.com/api/v3/mobile/showtimes/byvenue?"
HEADERS = {
    "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131 Safari/537.36",
    "x-app-code": "WEB",
    "x-region-code": REGION_CODE,
    "accept": "application/json, text/plain, */*",
    "accept-language": "en-US,en;q=0.9",
    "origin": "https://in.bookmyshow.com",
    "referer": "https://in.bookmyshow.com/",
    "sec-fetch-dest": "empty",
    "sec-fetch-mode": "cors",
    "sec-fetch-site": "same-origin",
}


def fetch_showtimes(venue_code, date_code):
    query = urllib.parse.urlencode(
        {
            "dateCode": date_code,
            "venueCode": venue_code,
            "regionCode": REGION_CODE,
            "appCode": "WEBV2",
            "token": BMS_TOKEN,
        }
    )
    req = urllib.request.Request(BMS_URL + query, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")[:500]
        raise RuntimeError(f"BookMyShow error {e.code} (server={e.headers.get('server')}, "
                           f"cf-mitigated={e.headers.get('cf-mitigated')}): {body}") from e


def send_telegram(text):
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    chat_id = os.environ["TELEGRAM_CHAT_ID"]
    data = urllib.parse.urlencode({"chat_id": chat_id, "text": text}).encode()
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=30) as resp:
            resp.read()
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Telegram error {e.code}: {e.read().decode(errors='replace')}") from e


def movie_titles_on(data, date_code):
    # Closed dates return another date's shows, so only count an exact date match.
    return [
        e.get("EventTitle", "")
        for sd in data.get("ShowDetails") or []
        if sd.get("Date") == date_code
        for e in sd.get("Event") or []
    ]


def check_venue(venue):
    first = fetch_showtimes(venue["code"], TODAY_CODE)
    window = {(TODAY + timedelta(days=i)).strftime("%Y%m%d") for i in range(CHECK_DAYS + 1)}
    open_dates = [
        d for d in first.get("ShowDatesArray", [])
        if d.get("DateCode") in window and d.get("isDisabled") is False
    ]

    print(f"== {venue['name']} ==")
    matches = []
    for d in open_dates:
        code = d["DateCode"]
        data = first if code == TODAY_CODE else fetch_showtimes(venue["code"], code)
        hit = [t for t in movie_titles_on(data, code) if MOVIE_PATTERN.search(t)]
        print(f"{d.get('DispDate')}: {'FOUND ' + hit[0] if hit else 'not listed'}")
        if hit:
            matches.append((d, hit[0]))

    if not matches:
        print("Movie bookings not open yet")
        return

    title = matches[0][1]
    names = ", ".join(d.get("DispDate") for d, _ in matches)
    link = (f"https://in.bookmyshow.com/cinemas/chennai/{venue['slug']}"
            f"/buytickets/{venue['code']}/{matches[0][0]['DateCode']}")
    print(f"Bookings have opened for {title}: {names}")
    send_telegram(f"🎬 {title} bookings have opened at {venue['name']} for: {names}\n{link}")
    print("Telegram notification sent")


def main():
    failures = []
    # One venue failing (e.g. a 403) must not stop the others from being checked.
    for venue in VENUES:
        try:
            check_venue(venue)
        except Exception as e:
            print(f"{venue['name']}: {e}", file=sys.stderr)
            failures.append(venue["code"])
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
