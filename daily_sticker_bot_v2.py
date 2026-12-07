import os
import sys
import time
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import requests

BASMALAH_SET = "NameOfGad"
BASMALAH_PICKS = [0, 1, 2, 10, 12, 13, 16, 21, 23, 24, 25, 27, 28, 30, 32, 33, 36, 37, 39, 40, 42, 43, 45, 48, 51, 53, 55, 57, 60, 63, 69, 72, 77, 97, 102, 103, 104, 113, 116, 117]

CALENDAR_SET = "arkatejaratpaiiz"
CALENDAR_FIRST_DAY = date(2026, 11, 26)
CALENDAR_MISSING = {date(2026, 11, 30)}
CALENDAR_LAST_DAY = date(2026, 12, 30)

TOKEN = os.environ["BOT_TOKEN"]
CHANNEL = os.environ["CHANNEL"]
TEST_CHAT = os.environ.get("TEST_CHAT")
API = f"https://api.telegram.org/bot{TOKEN}"
TZ = ZoneInfo("Asia/Tehran")


def get_set(name):
    r = requests.get(f"{API}/getStickerSet", params={"name": name}, timeout=30)
    r.raise_for_status()
    return r.json()["result"]["stickers"]


def send_sticker(chat, file_id):
    r = requests.post(f"{API}/sendSticker", data={"chat_id": chat, "sticker": file_id}, timeout=30)
    r.raise_for_status()


def send_text(chat, text):
    r = requests.post(f"{API}/sendMessage", data={"chat_id": chat, "text": text}, timeout=30)
    r.raise_for_status()


def is_friday(d):
    return d.weekday() == 4


def has_calendar_sticker(d):
    if d < CALENDAR_FIRST_DAY or d > CALENDAR_LAST_DAY:
        return False
    if d in CALENDAR_MISSING or is_friday(d):
        return False
    return True


def calendar_index(d):
    idx = 0
    cur = CALENDAR_FIRST_DAY
    while cur < d:
        if has_calendar_sticker(cur):
            idx += 1
        cur += timedelta(days=1)
    return idx


def stickers_for_day(d, basmalah, calendar):
    out = []
    if is_friday(d):
        print(f"{d} is Friday: nothing to send")
        return out
    pick = BASMALAH_PICKS[(d - CALENDAR_FIRST_DAY).days % len(BASMALAH_PICKS)]
    if pick < len(basmalah):
        out.append(("basmalah", basmalah[pick]["file_id"]))
    else:
        print(f"WARNING: basmalah pack has no sticker #{pick + 1}")
    if has_calendar_sticker(d):
        i = calendar_index(d)
        if i < len(calendar):
            out.append((f"calendar #{i}", calendar[i]["file_id"]))
        else:
            print(f"WARNING: calendar pack has no sticker #{i} for {d}")
    return out


def main():
    basmalah = get_set(BASMALAH_SET)
    calendar = get_set(CALENDAR_SET)
    print(f"Basmalah pack: {len(basmalah)}, calendar pack: {len(calendar)}")

    if len(sys.argv) >= 2 and sys.argv[1] == "--test":
        if not TEST_CHAT:
            sys.exit("Set TEST_CHAT first.")
        days = int(sys.argv[2]) if len(sys.argv) > 2 else 7
        start = datetime.now(TZ).date()
        for n in range(days):
            d = start + timedelta(days=n)
            send_text(TEST_CHAT, f"{d.isoformat()} ({d.strftime('%A')})")
            for _, fid in stickers_for_day(d, basmalah, calendar):
                send_sticker(TEST_CHAT, fid)
                time.sleep(0.5)
        return

    today = datetime.now(TZ).date()
    for label, fid in stickers_for_day(today, basmalah, calendar):
        send_sticker(CHANNEL, fid)
        print(f"Sent {label} for {today}")
        time.sleep(1)


if __name__ == "__main__":
    main()
