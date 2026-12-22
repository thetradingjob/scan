import io, json, re, time
from datetime import datetime, timedelta, timezone
import pandas as pd, requests

N500 = "{57960}"  # Chartink's code for Nifty 500
LISTS = "https://nsearchives.nseindia.com/content/indices/"

def breakout(unit):  # your monthly scan, repeated for day / week / month
    return (f"1 {unit} ago close > 2 {unit}s ago high and "
            f"2 {unit}s ago low < 3 {unit}s ago low")

# name: (condition, only these stocks)  where "all" = whole Nifty 500, "n100" = Nifty 50 + Next 50
SCANS = {
    "Monthly breakout (Nifty 500)": (breakout("month"), "all"),
    "Weekly breakout (Nifty 50 + Next 50)": (breakout("week"), "n100"),
    "Daily breakout (Nifty 50 + Next 50)": (breakout("day"), "n100"),
    "Below weekly EMA 100 (Nifty 500)": ("weekly close < weekly ema( weekly close , 100 )", "all"),
}

def symbols(name):
    try:
        r = requests.get(LISTS + name, headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
        r.raise_for_status()
        df = pd.read_csv(io.StringIO(r.text))
    except Exception:
        df = pd.read_csv(name)  # fallback: copy of the NSE file kept in the repo
    return set(df["Symbol"])

n100 = symbols("ind_nifty50list.csv") | symbols("ind_niftynext50list.csv")

s = requests.Session()
s.headers["User-Agent"] = "Mozilla/5.0"
page = s.get("https://chartink.com/screener/", timeout=30)
page.raise_for_status()
token = re.search(r'name="csrf-token" content="([^"]+)"', page.text).group(1)

scans = {}
for name, (cond, universe) in SCANS.items():
    r = s.post("https://chartink.com/screener/process",
               headers={"x-csrf-token": token, "Referer": "https://chartink.com/screener/"},
               data={"scan_clause": f"( {N500} ( {cond} ) )"}, timeout=30)
    r.raise_for_status()
    rows = r.json()["data"]
    if universe == "n100":
        rows = [x for x in rows if x.get("nsecode") in n100]
    scans[name] = [{k: x.get(k) for k in ("nsecode", "close", "per_chg", "volume")} for x in rows]
    time.sleep(3)

if not any(scans.values()):
    raise SystemExit("Chartink returned nothing; keeping old results")
now = datetime.now(timezone(timedelta(hours=5, minutes=30)))
with open("chartink.json", "w") as f:
    json.dump({"updated": now.strftime("%d %b %Y %H:%M IST"), "scans": scans}, f)
