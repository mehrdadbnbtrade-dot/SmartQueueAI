"""Probe public TSETMC CDN endpoints from GitHub Actions.

This is deliberately non-fatal for individual endpoints: network restrictions or
an unavailable endpoint are recorded in JSON so the workflow can still upload
the diagnostic report. No API key is required.
"""
from __future__ import annotations

import concurrent.futures
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

import requests

BASE = "https://cdn.tsetmc.com/api"
KNOWN_INSCODE = "17914401175772326"  # public example instrument code (اهرم)
TEST_DATE = "20261223"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json,text/plain,*/*",
    "Referer": "https://www.tsetmc.com/",
    "Origin": "https://www.tsetmc.com",
}

targets = {
    "cdn_time": f"{BASE}/StaticData/GetTime",
    "instrument_search": f"{BASE}/Instrument/GetInstrumentSearch/{quote('اهرم')}",
    "marketwatch": (
        f"{BASE}/ClosingPrice/GetMarketWatch?market=0"
        "&paperTypes[0]=1&paperTypes[1]=2&paperTypes[2]=3"
        "&paperTypes[3]=4&paperTypes[4]=5&paperTypes[5]=6"
        "&paperTypes[6]=7&paperTypes[7]=8&paperTypes[8]=9"
        "&withBestLimits=false&hEven=0&RefID=0"
    ),
    "closing_price_info": f"{BASE}/ClosingPrice/GetClosingPriceInfo/{KNOWN_INSCODE}",
    "daily_history": f"{BASE}/ClosingPrice/GetClosingPriceDailyList/{KNOWN_INSCODE}/0",
    "client_type": f"{BASE}/ClientType/GetClientType/{KNOWN_INSCODE}/1/0",
    "client_type_history": f"{BASE}/ClientType/GetClientTypeHistory/{KNOWN_INSCODE}/{TEST_DATE}",
    "best_limits": f"{BASE}/BestLimits/{KNOWN_INSCODE}",
    "best_limits_history": f"{BASE}/BestLimits/{KNOWN_INSCODE}/{TEST_DATE}",
    "trade_history": f"{BASE}/Trade/GetTradeHistory/{KNOWN_INSCODE}/{TEST_DATE}/false",
    "legacy_marketwatch": "https://old.tsetmc.com/tsev2/excel/MarketWatchPlus.aspx?d=0",
    "official_webgw_marketwatch": "https://webgw.tse.ir/InstrumentProvider/api/v1/MarketWatch/MarketWatchCash/fa",
    "google_control": "https://www.google.com",
}

out = Path("output")
out.mkdir(exist_ok=True)


def check(item):
    name, url = item
    started = time.monotonic()
    result = {"url": url}
    try:
        response = requests.get(url, headers=HEADERS, timeout=(5, 12))
        body = response.content or b""
        result.update(
            status_code=response.status_code,
            elapsed_sec=round(time.monotonic() - started, 3),
            content_type=response.headers.get("content-type", ""),
            bytes=len(body),
        )
        try:
            payload = response.json()
            result["payload_type"] = type(payload).__name__
            if isinstance(payload, dict):
                result["keys"] = list(payload)[:30]
                for key, value in payload.items():
                    if isinstance(value, list):
                        result["record_count"] = len(value)
                        result["record_key"] = key
                        break
            elif isinstance(payload, list):
                result["record_count"] = len(payload)
            (out / f"{name}.json").write_text(
                json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        except (ValueError, json.JSONDecodeError):
            result["sample"] = body[:250].decode("utf-8", errors="replace")
            if name == "legacy_marketwatch":
                (out / "legacy_marketwatch_sample.txt").write_text(
                    result["sample"], encoding="utf-8"
                )
    except requests.RequestException as exc:
        result.update(
            error=f"{type(exc).__name__}: {exc}",
            elapsed_sec=round(time.monotonic() - started, 3),
        )
    print(f"{name}: {result.get('status_code', result.get('error'))}", flush=True)
    return name, result


with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
    results = dict(executor.map(check, targets.items()))

report = {
    "checked_at_utc": datetime.now(timezone.utc).isoformat(),
    "source": "public TSETMC endpoints; no API key",
    "known_inscode": KNOWN_INSCODE,
    "test_date": TEST_DATE,
    "endpoints": results,
}
(out / "probe_report.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
)

reachable = [
    name for name, item in results.items()
    if item.get("status_code") == 200 and item.get("bytes", 0) > 0
]
print(f"Reachable HTTP 200 endpoints: {len(reachable)}/{len(results)}", flush=True)
print("Saved output/probe_report.json", flush=True)
