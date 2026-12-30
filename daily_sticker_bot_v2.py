import os
import sys
import time
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import requests

# ---------------- Basmalah pack ----------------
BASMALAH_SET = "NameOfGad"
BASMALAH_PICKS = [0, 1, 2, 10, 12, 13, 16, 21, 23, 24, 25, 27, 28, 30, 32, 33, 36, 37, 39, 40, 42, 43, 45, 48, 51, 53, 55, 57, 60, 63, 69, 72, 77, 97, 102, 103, 104, 113, 116, 117]
# Day 0 of the basmalah rotation. Keep it fixed so the order never shifts when packs change.
BASMALAH_ANCHOR = date(2026, 11, 26)

# ---------------- Calendar packs (one per season/month, in date order) ----------------
# Stickers inside a pack must be in date order, one per day, with Fridays left out.
# "missing" = extra days that have no sticker in that pack.
CALENDARS = [
    {   # autumn pack: 5 Azar 1405 -> 30 Azar 1405 (Yalda night)
        "set": "arkatejaratpaiiz",
        "first": date(2026, 11, 26),
        "last": date(2026, 12, 21),
        "missing": {date(2026, 11, 30)},
    },
    {   # winter pack: 1 Dey 1405 -> 30 Dey 1405 (created by create_sticker_pack.py)
        "set": "arkatejaratdey_by_ArkaEsfbot",
        "first": date(2026, 12, 22),
        "last": date(2027, 1, 20),
        "missing": set(),
    },
]

# Special days: this local sticker file replaces the calendar sticker on that date.
SPECIAL_DAYS = {
    date(2026, 12, 21): os.path.join(os.path.dirname(os.path.abspath(__file__)), "stickers", "yalda.webp"),  # Yalda night
    date(2026, 12, 31): os.path.join(os.path.dirname(os.path.abspath(__file__)), "stickers", "newyear_eve.webp"),  # 10 Dey, Christmas-style theme
}

# Autumn-night theme for the last week of autumn: one file per date (stickers/autumn_night/YYYY-MM-DD.webp).
_AN_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stickers", "autumn_night")
for _name in sorted(os.listdir(_AN_DIR)) if os.path.isdir(_AN_DIR) else []:
    if _name.endswith(".webp"):
        SPECIAL_DAYS[date.fromisoformat(_name[:-5])] = os.path.join(_AN_DIR, _name)

TOKEN = os.environ.get("BOT_TOKEN", "")
CHANNEL = os.environ.get("CHANNEL", "")
TEST_CHAT = os.environ.get("TEST_CHAT")
API = f"https://api.telegram.org/bot{TOKEN}"
TZ = ZoneInfo("Asia/Tehran")

MARKER = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".last_sent")

_cache = {}


def get_set(name):
    if name not in _cache:
        r = requests.get(f"{API}/getStickerSet", params={"name": name}, timeout=30)
        r.raise_for_status()
        _cache[name] = r.json()["result"]["stickers"]
    return _cache[name]


def send_sticker(chat, file_id):
    if isinstance(file_id, str) and file_id.startswith("file:"):
        with open(file_id[5:], "rb") as f:
            r = requests.post(f"{API}/sendSticker", data={"chat_id": chat}, files={"sticker": f}, timeout=60)
    else:
        r = requests.post(f"{API}/sendSticker", data={"chat_id": chat, "sticker": file_id}, timeout=30)
    r.raise_for_status()
    return r.json()["result"]["message_id"]


def send_text(chat, text):
    r = requests.post(f"{API}/sendMessage", data={"chat_id": chat, "text": text}, timeout=30)
    r.raise_for_status()


def is_friday(d):
    return d.weekday() == 4


def pack_for(d):
    """The calendar pack that covers day d, or None."""
    for p in CALENDARS:
        if p["first"] <= d <= p["last"]:
            return p
    return None


def has_calendar_sticker(d):
    p = pack_for(d)
    return bool(p) and not is_friday(d) and d not in p["missing"]


def calendar_index(p, d):
    """Position of day d inside its pack (days in order, skipping Fridays and missing days)."""
    idx = 0
    cur = p["first"]
    while cur < d:
        if not is_friday(cur) and cur not in p["missing"]:
            idx += 1
        cur += timedelta(days=1)
    return idx


def stickers_for_day(d):
    """List of (label, file_id). Raises only if a pack cannot be loaded."""
    out = []
    if is_friday(d):
        print(f"{d} is Friday: nothing to send")
        return out
    basmalah = get_set(BASMALAH_SET)
    pick = BASMALAH_PICKS[(d - BASMALAH_ANCHOR).days % len(BASMALAH_PICKS)]
    if pick < len(basmalah):
        out.append(("basmalah", basmalah[pick]["file_id"]))
    else:
        print(f"WARNING: basmalah pack has no sticker #{pick + 1}")
    if d in SPECIAL_DAYS:
        out.append(("special day", "file:" + SPECIAL_DAYS[d]))
    elif has_calendar_sticker(d):
        p = pack_for(d)
        i = calendar_index(p, d)
        try:
            cal = get_set(p["set"])
            if i < len(cal):
                out.append((f"calendar {p['set']} #{i}", cal[i]["file_id"]))
            else:
                print(f"WARNING: pack {p['set']} has no sticker #{i} for {d}")
        except Exception as e:
            print(f"ERROR: cannot load calendar pack {p['set']} for {d}: {e}")
            out.append(("calendar-error", None))
    else:
        print(f"No calendar sticker for {d} (Friday / missing / no pack)")
    return out


def channels():
    """CHANNEL may hold several targets separated by commas."""
    return [c.strip() for c in CHANNEL.split(",") if c.strip()]


def preflight():
    """Check token and channel access without sending anything. Returns the usable channels."""
    me = requests.get(f"{API}/getMe", timeout=30)
    me.raise_for_status()
    bot = me.json()["result"]
    print(f"Token OK: @{bot['username']}")
    ok = []
    for c in channels():
        try:
            ch = requests.get(f"{API}/getChat", params={"chat_id": c}, timeout=30)
            ch.raise_for_status()
            m = requests.get(f"{API}/getChatMember", params={"chat_id": c, "user_id": bot["id"]}, timeout=30).json()
            r = m.get("result", {})
            print(f"Channel OK: {ch.json()['result'].get('title')} | bot={r.get('status')}, can_post={r.get('can_post_messages')}")
            ok.append(c)
        except Exception as e:
            print(f"WARNING: cannot use channel {c}: {e}")
    return ok


def upload_test(chat):
    """Private test: upload every special-day sticker to one chat, then delete the messages again."""
    ids = []
    extra = os.environ.get("TEST_UPLOAD_FILES")
    if extra:  # comma-separated files to preview, sent in order
        for f in extra.split(","):
            mid = send_sticker(chat, "file:" + os.path.join(os.path.dirname(os.path.abspath(__file__)), f.strip()))
            print(f"Telegram accepted {f} (message {mid})")
        print("Kept messages (preview)")
        return
    for d, path in sorted(SPECIAL_DAYS.items()):
        if os.environ.get("TEST_UPLOAD_ONLY") and os.environ["TEST_UPLOAD_ONLY"] not in path:
            continue
        mid = send_sticker(chat, "file:" + path)  # raises if Telegram refuses the file
        print(f"Telegram accepted {path} (message {mid})")
        ids.append(mid)
    if os.environ.get("TEST_UPLOAD_KEEP"):
        print("Kept messages (no delete)")
        return
    time.sleep(20)
    for mid in ids:
        r = requests.post(f"{API}/deleteMessage", data={"chat_id": chat, "message_id": mid}, timeout=30)
        print(f"Deleted message {mid}: {r.json().get('ok')}")


def main():
    if os.environ.get("TEST_UPLOAD_CHAT") and os.environ.get("SCHEDULED") != "1":
        upload_test(os.environ["TEST_UPLOAD_CHAT"])
        return
    targets = preflight()
    if len(sys.argv) >= 2 and sys.argv[1] == "--test":
        if not TEST_CHAT:
            sys.exit("Set TEST_CHAT first.")
        days = int(sys.argv[2]) if len(sys.argv) > 2 else 7
        start = datetime.now(TZ).date()
        for n in range(days):
            d = start + timedelta(days=n)
            send_text(TEST_CHAT, f"{d.isoformat()} ({d.strftime('%A')})")
            for label, fid in stickers_for_day(d):
                if fid:
                    send_sticker(TEST_CHAT, fid)
                    time.sleep(0.5)
        return

    today = datetime.now(TZ).date()
    if os.environ.get("TEST_DATE") and os.environ.get("SCHEDULED") != "1":
        today = date.fromisoformat(os.environ["TEST_DATE"])  # manual preview of another day
    scheduled = os.environ.get("SCHEDULED") == "1"
    if scheduled and os.path.exists(MARKER):
        if open(MARKER).read().strip() == today.isoformat():
            print(f"Already sent for {today}, nothing to do")
            return
    failed = not targets
    items = stickers_for_day(today)
    for chan in targets:
        for label, fid in items:
            if fid is None:
                failed = True
                continue
            try:
                try:
                    send_sticker(chan, fid)
                except Exception as e:
                    if label != "special day":
                        raise
                    # Telegram refused the special sticker file: fall back to the normal calendar sticker
                    print(f"WARNING: special sticker failed ({e}); sending the normal calendar sticker instead")
                    p = pack_for(today)
                    send_sticker(chan, get_set(p["set"])[calendar_index(p, today)]["file_id"])
                print(f"Sent {label} to {chan} for {today}")
            except Exception as e:
                print(f"ERROR sending {label} to {chan}: {e}")
                failed = True
            time.sleep(1)
    if scheduled and targets:
        with open(MARKER, "w") as f:
            f.write(today.isoformat())
    if failed:
        sys.exit(1)  # basmalah was sent; the red X on GitHub tells you the calendar pack is missing


if __name__ == "__main__":
    main()
