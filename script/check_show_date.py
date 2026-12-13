#!/usr/bin/env python3
"""Check BookMyShow for a venue/date opening up and notify via Telegram."""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

VENUE_CODE = os.environ.get("VENUE_CODE", "RAKK")
REGION_CODE = os.environ.get("REGION_CODE", "CHEN")
VENUE_NAME = os.environ.get("VENUE_NAME", "Rakki Cinemas: OMR, Kelambakkam")
# Days after today to check; today is excluded because it is always open.
CHECK_DAYS = int(os.environ.get("CHECK_DAYS", "5"))
TODAY = datetime.now(timezone(timedelta(hours=5, minutes=30))).date()
# Any date works for the request; ShowDatesArray lists all dates regardless.
REQUEST_DATE_CODE = TODAY.strftime("%Y%m%d")
BMS_TOKEN = os.environ.get("BMS_TOKEN", "26x3aab5x746514b3b7b")

BMS_URL = "https://in.bookmyshow.com/api/v3/mobile/showtimes/byvenue?" + urllib.parse.urlencode(
    {
        "dateCode": REQUEST_DATE_CODE,
        "venueCode": VENUE_CODE,
        "regionCode": REGION_CODE,
        "appCode": "WEBV2",
        "token": BMS_TOKEN,
    }
)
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


def fetch_dates():
    req = urllib.request.Request(BMS_URL, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.load(resp).get("ShowDatesArray", [])
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")[:500]
        sys.exit(f"BookMyShow error {e.code} (server={e.headers.get('server')}, "
                 f"cf-mitigated={e.headers.get('cf-mitigated')}): {body}")


def send_telegram(text):
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    chat_id = os.environ["TELEGRAM_CHAT_ID"]
    data = urllib.parse.urlencode({"chat_id": chat_id, "text": text}).encode()
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=30) as resp:
            resp.read()
    except urllib.error.HTTPError as e:
        sys.exit(f"Telegram error {e.code}: {e.read().decode(errors='replace')}")


def main():
    dates = fetch_dates()
    window = {d.strftime("%Y%m%d") for d in (TODAY + timedelta(days=i) for i in range(1, CHECK_DAYS + 1))}
    checked = [d for d in dates if d.get("DateCode") in window]

    for d in checked:
        print(f"{d.get('DispDate')}: isDisabled={d.get('isDisabled')}")

    opened = [d for d in checked if d.get("isDisabled") is False]
    if not opened:
        print(f"Bookings not open for the next {CHECK_DAYS} days")
        return 0

    names = ", ".join(d.get("DispDate") for d in opened)
    link = f"https://in.bookmyshow.com/cinemas/chennai/{VENUE_CODE.lower()}/buytickets/{VENUE_CODE}/{opened[0].get('DateCode')}"
    print(f"Bookings have opened: {names}")
    send_telegram(f"🎬 Bookings have opened at {VENUE_NAME} for: {names}\n{link}")
    print("Telegram notification sent")
    return 0


if __name__ == "__main__":
    sys.exit(main())
