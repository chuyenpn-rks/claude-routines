import os
import re
import requests
from bs4 import BeautifulSoup
from datetime import datetime, timedelta, timezone

VN_TZ = timezone(timedelta(hours=7))

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "vi-VN,vi;q=0.9,en;q=0.8",
    "Referer": "https://sjc.com.vn/",
}


def fetch_via_api():
    resp = requests.get(
        "https://sjc.com.vn/GoldPrice/Services/PriceService.ashx",
        headers=HEADERS, timeout=15
    )
    resp.raise_for_status()
    data = resp.json()
    rows = []
    for item in data.get("data", []):
        name = item.get("name", "").strip()
        buy  = item.get("buy", "")
        sell = item.get("sell", "")
        if name and buy:
            rows.append({"name": name, "buy": buy, "sell": sell})
    return rows


def fetch_via_scrape():
    resp = requests.get("https://sjc.com.vn/", headers=HEADERS, timeout=15)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    rows = []
    for row in soup.select("tr"):
        cols = row.find_all("td")
        if len(cols) >= 3:
            name = cols[0].get_text(strip=True)
            buy  = cols[1].get_text(strip=True)
            sell = cols[2].get_text(strip=True)
            if name and re.search(r"\d{3}", buy) and re.search(r"\d{3}", sell):
                rows.append({"name": name, "buy": buy, "sell": sell})
    return rows


def fetch_via_webgia():
    resp = requests.get(
        "https://webgia.com/gia-vang/",
        headers={**HEADERS, "Referer": "https://webgia.com/"},
        timeout=15
    )
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    rows = []
    for row in soup.select("tr"):
        cols = row.find_all("td")
        if len(cols) >= 3:
            name = cols[0].get_text(strip=True)
            buy  = cols[1].get_text(strip=True)
            sell = cols[2].get_text(strip=True)
            if "SJC" in name.upper() and re.search(r"\d{2}", buy):
                rows.append({"name": name, "buy": buy, "sell": sell})
    return rows


def fetch_sjc_price():
    for fn in (fetch_via_api, fetch_via_scrape, fetch_via_webgia):
        try:
            rows = fn()
            if rows:
                print(f"  OK via {fn.__name__}: {len(rows)} rows")
                return rows
        except Exception as e:
            print(f"  {fn.__name__} failed: {e}")
    return []


def fmt(value):
    try:
        n = int(str(value).replace(",", "").replace(".", ""))
        return f"{n:,}".replace(",", ".")
    except (ValueError, TypeError):
        return str(value)


def build_telegram_message(rows, date_str):
    lines = [f"<b>Gia vang SJC — {date_str}</b>", ""]
    for item in rows:
        name = item["name"]
        buy  = fmt(item["buy"])
        sell = fmt(item["sell"])
        lines.append(f"<b>{name}</b>")
        lines.append(f"  Mua: {buy} d")
        lines.append(f"  Ban: {sell} d")
        lines.append("")
    lines.append("<i>Don vi: VND/luong | sjc.com.vn</i>")
    return "\n".join(lines)


def send_telegram(token, chat_id, text):
    url  = f"https://api.telegram.org/bot{token}/sendMessage"
    resp = requests.post(url, json={
        "chat_id":    chat_id,
        "text":       text,
        "parse_mode": "HTML",
    }, timeout=15)
    resp.raise_for_status()
    print(f"  Telegram sent to chat_id={chat_id}")


def main():
    now_vn       = datetime.now(VN_TZ)
    yesterday    = (now_vn - timedelta(days=1)).strftime("%d/%m/%Y")
    tg_token     = os.environ["TELEGRAM_BOT_TOKEN"]
    tg_chat_id   = os.environ["TELEGRAM_CHAT_ID"]

    print(f"Fetching SJC gold price for {yesterday} ...")
    rows = fetch_sjc_price()

    if not rows:
        rows = [{"name": "Khong lay duoc du lieu", "buy": "N/A", "sell": "N/A"}]

    message = build_telegram_message(rows, yesterday)
    print("Sending Telegram message ...")
    send_telegram(tg_token, tg_chat_id, message)
    print("Done.")


if __name__ == "__main__":
    main()
