import json, os, time, urllib.request

URL = "https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=300"
STATE = "state.json"
STOP = 0.005  # 0.5% stop loss


def ema(vals, n):
    k = 2 / (n + 1)
    e = vals[0]
    out = [e]
    for v in vals[1:]:
        e = v * k + e * (1 - k)
        out.append(e)
    return out


def close(s, price, why, t):
    p = s["position"]
    pnl = price - p["entry"] if p["side"] == "buy" else p["entry"] - price
    s["trades"].append({"side": p["side"], "entry": p["entry"], "exit": price,
                        "pnl": round(pnl, 2), "why": why, "time": t})
    s["position"] = None


req = urllib.request.Request(URL, headers={"User-Agent": "paper-bot"})
data = json.loads(urllib.request.urlopen(req, timeout=20).read())
c = sorted(data, key=lambda x: x[0])[:-1]  # drop the candle still forming

s = {"position": None, "trades": [], "last_candle": 0}
if os.path.exists(STATE):
    s = json.load(open(STATE))

last = c[-1]
if last[0] == s["last_candle"]:
    print("No new candle yet")
    raise SystemExit

s["last_candle"] = last[0]
t = time.strftime("%Y-%m-%d %H:%M", time.gmtime(last[0]))
price = last[4]
closes = [x[4] for x in c]
e9, e21 = ema(closes, 9), ema(closes, 21)
pos = s["position"]

# stop loss check (candle: time, low, high, open, close, volume)
if pos:
    if pos["side"] == "buy" and last[1] <= pos["stop"]:
        close(s, pos["stop"], "stop", t)
    elif pos["side"] == "sell" and last[2] >= pos["stop"]:
        close(s, pos["stop"], "stop", t)
    pos = s["position"]

up = e9[-2] <= e21[-2] and e9[-1] > e21[-1]
down = e9[-2] >= e21[-2] and e9[-1] < e21[-1]

if up and (not pos or pos["side"] == "sell"):
    if pos:
        close(s, price, "signal", t)
    s["position"] = {"side": "buy", "entry": price, "stop": price * (1 - STOP), "time": t}
elif down and (not pos or pos["side"] == "buy"):
    if pos:
        close(s, price, "signal", t)
    s["position"] = {"side": "sell", "entry": price, "stop": price * (1 + STOP), "time": t}

json.dump(s, open(STATE, "w"), indent=2)
total = round(sum(x["pnl"] for x in s["trades"]), 2)
print(t, "price", price, "trades", len(s["trades"]), "total pnl (USD per 1 BTC)", total)
