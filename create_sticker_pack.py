"""
One-time: create the Dey (winter) calendar sticker pack from stickers/dey/*.png
using the Telegram Bot API. Run it from GitHub Actions (create_pack.yml).
Safe to run twice: if the pack already exists it does nothing.

Env: BOT_TOKEN, OWNER_ID (numeric Telegram id of the pack owner; must have pressed Start on the bot)
"""
import glob
import json
import os
import sys

import requests

TOKEN = os.environ["BOT_TOKEN"]
OWNER_ID = int(os.environ["OWNER_ID"])
API = f"https://api.telegram.org/bot{TOKEN}"

NAME = "arkatejaratdey_by_ArkaEsfbot"      # must end with _by_<bot username>
TITLE = "آرکا تجارت آیریک (دی ۱۴۰۵)"
EMOJI = "❄️"
FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stickers", "dey")

r = requests.get(f"{API}/getStickerSet", params={"name": NAME}, timeout=30)
if r.ok:
    print(f"Pack {NAME} already exists with {len(r.json()['result']['stickers'])} stickers. Nothing to do.")
    sys.exit(0)

files = sorted(glob.glob(os.path.join(FOLDER, "*.png")))
if not files:
    sys.exit("No PNG files found in stickers/dey")
if len(files) > 50:
    sys.exit("More than 50 stickers: add the rest with addStickerToSet")

stickers = []
upload = {}
for i, path in enumerate(files):
    key = f"s{i:02d}"
    stickers.append({"sticker": f"attach://{key}", "format": "static", "emoji_list": [EMOJI]})
    upload[key] = (os.path.basename(path), open(path, "rb"), "image/png")

r = requests.post(
    f"{API}/createNewStickerSet",
    data={"user_id": OWNER_ID, "name": NAME, "title": TITLE, "stickers": json.dumps(stickers)},
    files=upload,
    timeout=180,
)
print(r.status_code, r.text)
r.raise_for_status()
print(f"Created https://t.me/addstickers/{NAME} with {len(files)} stickers")
