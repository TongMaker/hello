"""Build data.json (top-10 trending US stocks) and publish it to the Hugging Face Space.

List of tickers: Yahoo Finance trending (no key). Falls back to a default watchlist if Yahoo is unreachable.
Prices/history: Twelve Data (free key, env TWELVEDATA_API_KEY). Upload: HF_TOKEN.
"""
import io, json, os, re, sys, time, urllib.parse, urllib.request
from datetime import datetime, timezone
from render import render_html

SPACE = os.environ.get("HF_SPACE", "Tongmaker/trending-stocks-dashboard")
TD_KEY = os.environ["TWELVEDATA_API_KEY"]
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36"}
DEFAULT = ["NVDA", "TSLA", "AAPL", "AMD", "PLTR", "MSFT", "AMZN", "META", "GOOGL", "AVGO", "NFLX", "INTC"]
NAMES = {"NVDA": "NVIDIA", "TSLA": "Tesla", "AAPL": "Apple", "AMD": "Advanced Micro Devices", "PLTR": "Palantir",
         "MSFT": "Microsoft", "AMZN": "Amazon", "META": "Meta Platforms", "GOOGL": "Alphabet", "AVGO": "Broadcom",
         "NFLX": "Netflix", "INTC": "Intel"}


def http_json(url, headers=None, retries=3):
    err = None
    for i in range(retries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}), timeout=25) as r:
                return json.load(r)
        except Exception as e:
            err = e
            time.sleep(2 * (i + 1))
    raise err


def trending():
    for host in ("query1", "query2"):
        try:
            j = http_json(f"https://{host}.finance.yahoo.com/v1/finance/trending/US?count=25", UA)
            syms = [q["symbol"] for q in j["finance"]["result"][0]["quotes"] if re.fullmatch(r"[A-Z]{1,5}", q["symbol"])]
            if len(syms) >= 10:
                return syms[:14], "Yahoo Finance trending"
        except Exception as e:
            print("yahoo trending failed:", e)
    return DEFAULT, "default watchlist (Yahoo trending unavailable)"


def history(sym):
    q = urllib.parse.urlencode({"symbol": sym, "interval": "1day", "outputsize": 260, "apikey": TD_KEY})
    j = http_json("https://api.twelvedata.com/time_series?" + q, retries=1)
    if j.get("status") == "error" or "values" not in j:
        raise RuntimeError(j.get("message", "no values"))
    rows = list(reversed(j["values"]))  # oldest -> newest
    closes = [float(r["close"]) for r in rows]
    if len(closes) < 3:
        raise RuntimeError("too little history")
    price, prev = closes[-1], closes[-2]
    return {"sym": sym, "name": NAMES.get(sym) or j.get("meta", {}).get("symbol", sym), "price": price,
            "chg": (price - prev) / prev * 100, "lo": min(float(r["low"]) for r in rows),
            "hi": max(float(r["high"]) for r in rows), "closes": closes[-22:], "asof": rows[-1]["datetime"]}


syms, source = trending()
print("candidates:", syms, "|", source)
out = []
for s in syms:
    if len(out) == 10:
        break
    try:
        out.append(history(s))
        print("ok", s)
    except Exception as e:
        print("skip", s, e)
    time.sleep(8)  # free tier: 8 requests / minute

if len(out) < 5:
    sys.exit("too little data; keeping the previous data.json")

payload = {"updated": datetime.now(timezone.utc).isoformat(timespec="seconds"), "source": source, "stocks": out}
from huggingface_hub import CommitOperationAdd, HfApi
html = render_html(payload)  # fresh, self-contained index.html on every run
HfApi().create_commit(repo_id=SPACE, repo_type="space", commit_message="Update market data " + payload["updated"],
    operations=[CommitOperationAdd("index.html", io.BytesIO(html.encode())),
                CommitOperationAdd("data.json", io.BytesIO(json.dumps(payload).encode()))])
print("uploaded", len(out), "stocks at", payload["updated"])
