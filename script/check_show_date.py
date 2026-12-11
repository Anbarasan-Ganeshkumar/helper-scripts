#!/usr/bin/env python3
"""Check BookMyShow for a venue/date opening up and notify via Telegram."""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

VENUE_CODE = os.environ.get("VENUE_CODE", "RAKK")
REGION_CODE = os.environ.get("REGION_CODE", "CHEN")
TARGET_DATE_CODE = os.environ.get("TARGET_DATE_CODE", "20261212")
VENUE_NAME = os.environ.get("VENUE_NAME", "Rakki Cinemas: OMR, Kelambakkam")
# Any date works for the request; ShowDatesArray lists all dates regardless.
REQUEST_DATE_CODE = os.environ.get("REQUEST_DATE_CODE", "20261211")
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
}


def fetch_dates():
    req = urllib.request.Request(BMS_URL, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp).get("ShowDatesArray", [])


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
    target = next((d for d in dates if d.get("DateCode") == TARGET_DATE_CODE), None)

    if target is None:
        print(f"{TARGET_DATE_CODE} not present in response yet "
              f"({[d.get('DateCode') for d in dates]})")
        return 0

    print(f"{target.get('DispDate')}: isDisabled={target.get('isDisabled')}")
    if target.get("isDisabled") is False:
        link = f"https://in.bookmyshow.com/cinemas/chennai/{VENUE_CODE.lower()}/buytickets/{VENUE_CODE}/{TARGET_DATE_CODE}"
        send_telegram(
            f"🎬 Bookings open for {target.get('DispDate')} at {VENUE_NAME}!\n{link}"
        )
        print("Telegram notification sent")
    return 0


if __name__ == "__main__":
    sys.exit(main())
