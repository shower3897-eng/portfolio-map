"""Read a private workbook; publish the six user-approved portfolio fields.

Keep the workbook outside this public repository. Never log private workbook inputs.
Usage: python scripts/project_portfolio.py PRIVATE_XLSX OUTPUT_JSON
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time
import json
import math
import os
from pathlib import Path
import posixpath
import tempfile
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")
NS = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
SYMBOLS = {
    "HD현대중공업": "329180.KS", "HD한국조선해양": "009540.KS",
    "한국카본": "017960.KS", "삼성중공업": "010140.KS",
    "한화엔진": "082740.KS", "동성화인텍": "033500.KQ",
    "대한조선": "439260.KS", "케이엠더블유": "032500.KQ",
    "에치에프알": "230240.KQ", "SK하이닉스": "000660.KS",
    "삼성SDI": "006400.KS", "삼성전자우": "005935.KS",
    "HD현대마린엔진": "071970.KS", "하이브": "352820.KS",
    "RFHIC": "218410.KQ", "오이솔루션": "138080.KQ",
    "진에어": "272450.KS", "와이지원": "019210.KQ", "와이지-원": "019210.KQ",
}
CASH = {"현금", "카뱅", "현금성", "예수금"}
FIELDS = {"name", "weight", "dailyChange", "holdingReturn", "quantity", "purchasePrice"}


def require(condition, code):
    if not condition:
        raise ValueError(code)


def number(value, positive=False):
    require(isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value) and (value > 0 if positive else value >= 0), "schema_changed")
    return float(value)


def extract(path):
    with zipfile.ZipFile(path) as z:
        require(z.testzip() is None, "schema_changed")
        strings = []
        if "xl/sharedStrings.xml" in z.namelist():
            strings = ["".join(x.itertext()) for x in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("s:si", NS)]
        sheets = ET.fromstring(z.read("xl/workbook.xml")).findall("s:sheets/s:sheet", NS)
        sheet = next((x for x in sheets if x.get("name") == "포트"), None)
        require(sheet is not None, "schema_changed")
        rid = sheet.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        target = next(x.get("Target") for x in rels if x.get("Id") == rid)
        part = target.lstrip("/") if target.startswith("/") else posixpath.normpath("xl/" + target)
        cells = {}
        for _, row in ET.iterparse(z.open(part), events=("end",)):
            if row.tag != "{" + NS["s"] + "}row":
                continue
            if int(row.get("r")) > 80:
                break
            for cell in row.findall("s:c", NS):
                v = cell.find("s:v", NS)
                value = v.text if v is not None else None
                if cell.get("t") == "s" and value is not None:
                    value = strings[int(value)]
                elif cell.get("t") == "inlineStr":
                    value = "".join(cell.find("s:is", NS).itertext())
                elif value is not None and cell.get("t", "n") == "n":
                    value = float(value)
                cells[cell.get("r")] = value
            row.clear()
    require(str(cells.get("A1", "")).startswith("메인포트") and
            [cells.get(x + "2") for x in "ABCD"] == ["종목", "수량", "현재가", "매수가"], "schema_changed")
    positions, cash, ended = [], 0.0, False
    for row in range(3, 81):
        name = cells.get(f"A{row}")
        if not name:
            ended = True
            break
        if name in CASH:
            cash += number(cells.get(f"J{row}") or 0)
            continue
        quantity = number(cells.get(f"B{row}") or 0)
        if quantity == 0:
            continue
        require(name in SYMBOLS, "schema_changed")
        cost = number(cells.get(f"D{row}"), positive=True)
        positions.append({"name": name, "symbol": SYMBOLS[name], "quantity": quantity, "cost": cost})
    require(ended and positions and len({x["name"] for x in positions}) == len(positions), "schema_changed")
    return positions, cash


def recent_closes(symbol, now=None):
    now = now or datetime.now(KST)
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?range=1mo&interval=1d&events=history"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as response:
        data = json.load(response)
    results = data.get("chart", {}).get("result")
    require(results and len(results) == 1, "quote_unavailable")
    block = results[0]
    require(block["meta"].get("symbol") == symbol and block["meta"].get("currency") == "KRW"
            and block["meta"].get("exchangeTimezoneName") == "Asia/Seoul", "quote_unavailable")
    rows = {}
    closes = block.get("indicators", {}).get("quote", [{}])[0].get("close", [])
    for timestamp, close in zip(block.get("timestamp", []), closes):
        if close is None:
            continue
        require(isinstance(close, (int, float)) and not isinstance(close, bool)
                and math.isfinite(close) and close > 0, "quote_unavailable")
        day = datetime.fromtimestamp(timestamp, KST).date()
        if day > now.date() or day.weekday() >= 5:
            continue
        if day == now.date() and now.time().replace(tzinfo=None) < time(15, 30):
            continue
        rows[day.isoformat()] = float(close)
    require(len(rows) >= 2, "quote_unavailable")
    days = sorted(rows)
    return {"latest": {"date": days[-1], "close": rows[days[-1]]},
            "previous": {"date": days[-2], "close": rows[days[-2]]}}


def project(positions, cash, quotes, modified_at=None):
    dates, previous_dates, items = set(), set(), []
    for p in positions:
        q = quotes[p["symbol"]]
        price, previous = q["latest"]["close"], q["previous"]["close"]
        require(price > 0 and previous > 0 and math.isfinite(price) and math.isfinite(previous), "quote_unavailable")
        dates.add(q["latest"]["date"])
        previous_dates.add(q["previous"]["date"])
        items.append({"name": p["name"], "weight": p["quantity"] * price,
                      "dailyChange": (price / previous - 1) * 100,
                      "holdingReturn": (price / p["cost"] - 1) * 100,
                      "quantity": p["quantity"], "purchasePrice": p["cost"]})
    require(len(dates) == len(previous_dates) == 1 and next(iter(previous_dates)) < next(iter(dates)), "quote_unavailable")
    if cash > 0:
        items.append({"name": "현금성", "weight": cash, "dailyChange": None, "holdingReturn": None,
                      "quantity": None, "purchasePrice": None})
    total = sum(x["weight"] for x in items)
    require(total > 0 and math.isfinite(total), "schema_changed")
    for item in items:
        item["weight"] = item["weight"] / total * 100
        require(set(item) == FIELDS and all(v is None or (isinstance(v, (int, float)) and math.isfinite(v))
                for k, v in item.items() if k != "name"), "schema_changed")
    now = datetime.now(KST).isoformat(timespec="seconds")
    result = {"asOfDate": next(iter(dates)), "previousTradingDate": next(iter(previous_dates)),
              "updatedAt": now, "holdingsUpdatedAt": now, "items": sorted(items, key=lambda x: -x["weight"])}
    if modified_at:
        result["holdingsSourceModifiedAt"] = modified_at
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("workbook")
    parser.add_argument("output")
    parser.add_argument("--source-modified-at")
    parser.add_argument("--expected-date")
    args = parser.parse_args()
    code = "schema_changed"
    try:
        positions, cash = extract(args.workbook)
        code = "quote_unavailable"
        symbols = sorted({x["symbol"] for x in positions})
        with ThreadPoolExecutor(max_workers=4) as pool:
            quotes = dict(zip(symbols, pool.map(recent_closes, symbols)))
        result = project(positions, cash, quotes, args.source_modified_at)
        require(not args.expected_date or result["asOfDate"] == args.expected_date, "quote_unavailable")
        path = Path(args.output)
        old = json.loads(path.read_text()) if path.exists() else None
        keys = ("asOfDate", "previousTradingDate", "items", "holdingsSourceModifiedAt")
        changed = old is None or any(old.get(k) != result.get(k) for k in keys)
        if changed:
            path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as f:
                json.dump(result, f, ensure_ascii=False, indent=2, allow_nan=False)
                f.write("\n")
                temporary = f.name
            os.replace(temporary, path)
        print(json.dumps({"ok": True, "changed": changed, "quoteDate": result["asOfDate"], "items": len(result["items"])}))
    except Exception:
        print(json.dumps({"ok": False, "error": code}))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

