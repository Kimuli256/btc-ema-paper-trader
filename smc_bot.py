import json
import os
import requests

PAIR = "XBTUSD"
INTERVAL = 5  # minutes
SWING = 3  # candles each side to define a swing high or low
RR = 2.0  # profit target = 2 x the risk
LOG_FILE = "trades.json"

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
    last = c[-2]
    idx = len(c) - 2
    prev_highs = [h for i, h in highs if i < idx - SWING]
    prev_lows = [l for i, l in lows if i < idx - SWING]
    if prev_highs and last["c"] > prev_highs[-1]:
        return "bull", prev_highs[-1]
    if prev_lows and last["c"] < prev_lows[-1]:
        return "bear", prev_lows[-1]
    return None, None


def load_log():
    try:
        with open(LOG_FILE) as f:
            return json.load(f)
    except Exception:
        return []


def save_log(trades):
    with open(LOG_FILE, "w") as f:
        json.dump(trades, f, indent=2)


def update_open_trades(trades, c):
    """Check open trades against candles that formed after entry."""
    for t in trades:
        if t["status"] != "open":
            continue
        for k in c:
            if k["t"] <= t["entry_time"]:
                continue
            if t["side"] == "BUY":
                hit_stop = k["l"] <= t["stop"]
                hit_target = k["h"] >= t["target"]
            else:
                hit_stop = k["h"] >= t["stop"]
                hit_target = k["l"] <= t["target"]
            if hit_stop or hit_target:
                # if both in one candle, assume the worst: stop first
                t["status"] = "loss" if hit_stop else "win"
                t["close_time"] = k["t"]
                send_telegram(
                    f"Paper trade closed: {t['side']} BTC from {t['entry']:.2f} -> {t['status'].upper()}"
                )
                break


def summary(trades):
    wins = sum(1 for t in trades if t["status"] == "win")
    losses = sum(1 for t in trades if t["status"] == "loss")
    open_n = sum(1 for t in trades if t["status"] == "open")
    print(f"Trades: {wins} wins, {losses} losses, {open_n} open")


def main():
    c = get_candles()
    trades = load_log()
    update_open_trades(trades, c)

    gaps = find_fvgs(c)
    highs, lows = find_swings(c)
    bos, level = find_bos(c, highs, lows)

    price = c[-2]["c"]
    print("Last closed price:", price)
    print("Fair value gaps found:", len(gaps))
    print("Break of structure:", bos, level)

    has_open = any(t["status"] == "open" for t in trades)
    last_time = c[-2]["t"]
    already = any(t["entry_time"] == last_time for t in trades)

    if bos and not has_open and not already:
        want = "bull" if bos == "bull" else "bear"
        recent = [g for g in gaps if g[1] == want and g[0] >= len(c) - 30]
        if recent:
            g = recent[-1]
            entry = price
            if bos == "bull":
                stop = g[2]
                risk = entry - stop
                target = entry + RR * risk
                side = "BUY"
            else:
                stop = g[3]
                risk = stop - entry
                target = entry - RR * risk
                side = "SELL"
            if risk > 0:
                trade = {
                    "side": side,
                    "entry": entry,
                    "stop": stop,
                    "target": target,
                    "entry_time": last_time,
                    "status": "open",
                }
                trades.append(trade)
                msg = (
                    f"PAPER {side} BTC at {entry:.2f}, stop {stop:.2f}, target {target:.2f}"
                )
                print(msg)
                send_telegram(msg)
            else:
                print("Signal skipped: invalid risk")
        else:
            print("Break of structure but no recent gap")
    else:
        print("No new signal")

    save_log(trades)
    summary(trades)


main()
