import os
import requests

PAIR = "XBTUSD"
INTERVAL = 5  # minutes
SWING = 3  # candles each side to define a swing high or low

TG_TOKEN = os.environ.get("TELEGRAM_TOKEN")
TG_CHAT = os.environ.get("TELEGRAM_CHAT_ID")


def send_telegram(text):
    if not TG_TOKEN or not TG_CHAT:
        print("Telegram secrets missing, skipping alert")
        return
    try:
        r = requests.post(
            f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage",
            data={"chat_id": TG_CHAT, "text": text},
            timeout=20,
        )
        print("Telegram status:", r.status_code)
    except Exception as e:
        print("Telegram failed:", type(e).__name__)


def get_candles():
    url = "https://api.kraken.com/0/public/OHLC"
    r = requests.get(url, params={"pair": PAIR, "interval": INTERVAL}, timeout=20)
    r.raise_for_status()
    data = r.json()
    if data.get("error"):
        raise RuntimeError(str(data["error"]))
    result = data["result"]
    key = [k for k in result.keys() if k != "last"][0]
    rows = result[key][-200:]
    return [
        {"t": k[0], "o": float(k[1]), "h": float(k[2]), "l": float(k[3]), "c": float(k[4])}
        for k in rows
    ]


def find_fvgs(c):
    """Three-candle fair value gaps. Returns list of (index, type, low, high)."""
    gaps = []
    for i in range(2, len(c)):
        a, b, d = c[i - 2], c[i - 1], c[i]
        if d["l"] > a["h"]:
            gaps.append((i, "bull", a["h"], d["l"]))
        elif d["h"] < a["l"]:
            gaps.append((i, "bear", d["h"], a["l"]))
    return gaps


def find_swings(c):
    highs, lows = [], []
    for i in range(SWING, len(c) - SWING):
        window = c[i - SWING : i + SWING + 1]
        if c[i]["h"] == max(x["h"] for x in window):
            highs.append((i, c[i]["h"]))
        if c[i]["l"] == min(x["l"] for x in window):
            lows.append((i, c[i]["l"]))
    return highs, lows


def find_bos(c, highs, lows):
    """Break of structure on the latest closed candle."""
    last = c[-2]
    idx = len(c) - 2
    prev_highs = [h for i, h in highs if i < idx - SWING]
    prev_lows = [l for i, l in lows if i < idx - SWING]
    if prev_highs and last["c"] > prev_highs[-1]:
        return "bull", prev_highs[-1]
    if prev_lows and last["c"] < prev_lows[-1]:
        return "bear", prev_lows[-1]
    return None, None


def main():
    c = get_candles()
    gaps = find_fvgs(c)
    highs, lows = find_swings(c)
    bos, level = find_bos(c, highs, lows)

    price = c[-2]["c"]
    print("Last closed price:", price)
    print("Fair value gaps found:", len(gaps))
    print("Break of structure:", bos, level)

    if bos == "bull":
        recent = [g for g in gaps if g[1] == "bull" and g[0] >= len(c) - 30]
        if recent:
            g = recent[-1]
            msg = f"SIGNAL: BUY BTC near {g[2]:.2f}-{g[3]:.2f}, stop below {g[2]:.2f} (price {price})"
            print(msg)
            send_telegram(msg)
            return
    if bos == "bear":
        recent = [g for g in gaps if g[1] == "bear" and g[0] >= len(c) - 30]
        if recent:
            g = recent[-1]
            msg = f"SIGNAL: SELL BTC near {g[2]:.2f}-{g[3]:.2f}, stop above {g[3]:.2f} (price {price})"
            print(msg)
            send_telegram(msg)
            return
    print("No signal right now")


if os.environ.get("TELEGRAM_TEST") == "1":
    send_telegram("Test alert from your SMC bot. Telegram is connected.")

main()
