import json, os, time, urllib.request, urllib.parse

URL = "https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=300"
STATE = "state.json"
STOP = 0.005  # 0.5% stop loss


def notify(text):
    token = os.environ.get("TELEGRAM_TOKEN")
    chat = os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat:
        return
    try:
        body = urllib.parse.urlencode({"chat_id": chat, "text": text}).encode()
        urllib.request.urlopen(
            "https://api.telegram.org/bot" + token + "/sendMessage", body, timeout=20)
    except Exception as e:
        print("telegram error:", type(e).__name__)


def ema(vals, n):
    k = 2 / (n + 1)
    e = vals[0]
    out = [e]
    for v in vals[1:]:
        e = v * k + e * (1 - k)
        out.append(e)
    return out


def total_pnl(s):
    return round(sum(x["pnl"] for x in s["trades"]), 2)


def status(s, price):
    p = s["position"]
    if p:
        pos = p["side"].upper() + " at " + str(p["entry"])
    else:
        pos = "none"
    return ("Status\nBTC price: " + str(price) + "\nOpen position: " + pos +
            "\nClosed trades: " + str(len(s["trades"])) +
            "\nTotal PnL (USD per 1 BTC): " + str(total_pnl(s)))


def close(s, price, why, t):
    p = s["position"]
    pnl = price - p["entry"] if p["side"] == "buy" else p["entry"] - price
    s["trades"].append({"side": p["side"], "entry": p["entry"], "exit": price,
                        "pnl": round(pnl, 2), "why": why, "time": t})
    s["position"] = None
    notify("CLOSED " + p["side"].upper() + " at " + str(round(price, 2)) +
           " (" + why + ")\nPnL: " + str(round(pnl, 2)) +
           "\nTotal PnL: " + str(total_pnl(s)))


manual = os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"

req = urllib.request.Request(URL, headers={"User-Agent": "paper-bot"})
data = json.loads(urllib.request.urlopen(req, timeout=20).read())
c = sorted(data, key=lambda x: x[0])[:-1]  # drop the candle still forming

s = {"position": None, "trades": [], "last_candle": 0}
if os.path.exists(STATE):
    s = json.load(open(STATE))

last = c[-1]
price = last[4]

if last[0] == s["last_candle"]:
    print("No new candle yet")
    if manual:
        notify(status(s, price))
    raise SystemExit

s["last_candle"] = last[0]
t = time.strftime("%Y-%m-%d %H:%M", time.gmtime(last[0]))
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
    notify("OPENED BUY at " + str(price) + "\nStop: " + str(round(price * (1 - STOP), 2)))
elif down and (not pos or pos["side"] == "buy"):
    if pos:
        close(s, price, "signal", t)
    s["position"] = {"side": "sell", "entry": price, "stop": price * (1 + STOP), "time": t}
    notify("OPENED SELL at " + str(price) + "\nStop: " + str(round(price * (1 + STOP), 2)))

json.dump(s, open(STATE, "w"), indent=2)
if manual:
    notify(status(s, price))
print(t, "price", price, "trades", len(s["trades"]), "total pnl (USD per 1 BTC)", total_pnl(s))
