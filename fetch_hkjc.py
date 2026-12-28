import os, json, csv, datetime, requests

HK_TZ = datetime.timezone(datetime.timedelta(hours=8))
now = datetime.datetime.now(HK_TZ)
today = now.strftime("%Y-%m-%d")
stamp = now.strftime("%Y%m%d_%H%M%S")

OUT_DIR = "odds"
os.makedirs(OUT_DIR, exist_ok=True)

venues = ["HV", "ST"]
rows = []
errors = []

def fetch_odds(venue, race):
    url = f"https://bet.hkjc.com/racing/getJSON.aspx?type=winplaodds&date={today}&venue={venue}&race={race}"
    try:
        r = requests.get(
            url,
            timeout=15,
            headers={
                "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X)",
                "Referer": "https://bet.hkjc.com/racing/index.aspx",
                "Accept": "application/json,text/plain,*/*"
            }
        )
        text = r.text.strip()
        if r.status_code == 200:
            if text.startswith("{") or text.startswith("["):
                try:
                    return r.json()
                except Exception as e:
                    errors.append(f"{venue} R{race}: JSON decode error {e}")
            else:
                snippet = " ".join(text.split())[:160]
                errors.append(f"{venue} R{race}: NOT JSON | {snippet}")
        else:
            errors.append(f"{venue} R{race}: HTTP {r.status_code} len={len(text)}")
    except Exception as e:
        errors.append(f"{venue} R{race}: {str(e)}")
    return None

for venue in venues:
    for race in range(1, 12):
        data = fetch_odds(venue, race)
        if not data:
            continue
        rows.append({
            "time": now.isoformat(),
            "venue": venue,
            "race": race,
            "raw": json.dumps(data, ensure_ascii=False)
        })
        with open(f"{OUT_DIR}/{today}_{venue}_R{race}.json", "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

status = {
    "time": now.isoformat(),
    "date": today,
    "snapshots": len(rows),
    "errors_sample": errors[:12]
}
with open(f"{OUT_DIR}/latest_status.json", "w", encoding="utf-8") as f:
    json.dump(status, f, ensure_ascii=False, indent=2)

if rows:
    csv_path = f"{OUT_DIR}/summary_{today}_{stamp}.csv"
    with open(csv_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=["time", "venue", "race", "raw"])
        writer.writeheader()
        writer.writerows(rows)

token = os.getenv("TELEGRAM_TOKEN")
chat_id = os.getenv("TELEGRAM_CHAT_ID")
if token and chat_id:
    msg = f"HKJC odds run: {today} {stamp} | snapshots={len(rows)} | errors={len(errors)}"
    try:
        requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            data={"chat_id": chat_id, "text": msg},
            timeout=10
        )
    except Exception as e:
        print("telegram error:", e)

print("Done. snapshots:", len(rows), "errors:", len(errors))
