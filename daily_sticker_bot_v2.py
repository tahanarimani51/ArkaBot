"""
Daily sticker bot for the Arka Tejarat Irik channel.

Every day it sends:
  1) one Basmalah sticker (alternating between the two picked ones)
  2) the calendar sticker matching today's date (skipped on Fridays / missing days)

Setup:
  pip install requests tzdata
  set BOT_TOKEN=...             (from BotFather)
  set CHANNEL=@arkatejaratayrik (bot must be channel admin)
  set TEST_CHAT=123456789       (optional, your own numeric id, for --test)

Run once a day (e.g. 07:59) with Windows Task Scheduler:
  python daily_sticker_bot_v2.py

Preview next 7 days privately, nothing goes to the channel:
  python daily_sticker_bot_v2.py --test 7
"""
import os
import sys
import time
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import requests

# ----------------- settings -----------------
BASMALAH_SET = "NameOfGad"
# Pack positions 1, 2, 4, 12, 13, 14, 17, 28 (counted from top-left), written 0-based.
# One is sent per day, cycling through them in this order.
BASMALAH_PICKS = [0, 1, 3, 11, 12, 13, 16, 27]

CALENDAR_SET = "arkatejaratpaiiz"
CALENDAR_FIRST_DAY = date(2026, 11, 26)   # Thu 5 Azar 1405 = first sticker
CALENDAR_MISSING = {date(2026, 11, 30)}   # days that have no sticker in the pack (Mon 9 Azar)
SKIP_FRIDAYS = True                        # pack has no Friday stickers
CALENDAR_LAST_DAY = date(2026, 12, 30)    # Wed 9 Dey 1405 = last sticker
# --------------------------------------------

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
    if d in CALENDAR_MISSING:
        return False
    if SKIP_FRIDAYS and is_friday(d):
        return False
    return True


def calendar_index(d):
    """Position of day d in the calendar pack (sequential, skipping Fridays/missing days)."""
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
    out.append(("basmalah", basmalah[pick]["file_id"]))
    if has_calendar_sticker(d):
        i = calendar_index(d)
        if i < len(calendar):
            out.append((f"calendar #{i}", calendar[i]["file_id"]))
        else:
            print(f"WARNING: calendar pack has no sticker #{i} for {d}")
    else:
        print(f"No calendar sticker for {d} (Friday / missing / out of range)")
    return out


def main():
    basmalah = get_set(BASMALAH_SET)
    calendar = get_set(CALENDAR_SET)
    print(f"Basmalah pack: {len(basmalah)} stickers, calendar pack: {len(calendar)} stickers")

    if len(sys.argv) >= 2 and sys.argv[1] == "--test":
        if not TEST_CHAT:
            sys.exit("Set TEST_CHAT to your own chat id first.")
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
