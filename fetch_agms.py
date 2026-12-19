import json
import os
import sys
import time

import requests

URL = "https://nepalipaisa.com/api/GetAgms"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
    "Referer": "https://nepalipaisa.com/agm",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "X-Requested-With": "XMLHttpRequest",
}

FIELDS = [
    "sn", "agmId", "companyId", "stockSymbol",
    "fiscalYearBS", "fileName",
    "type", "agmName", "agenda",
    "agmDateBS", "bookCloseDateBS",
    "isActive",
]

OUTPUT = "result.json"
LAST_RUN = "last_run.txt"
RETRIES = 3


def build_params():
    return {
        "stockSymbol": "",
        "sectorCode": "",
        "fiscalYearId": 0,
        "pageNo": 1,
        "itemsPerPage": 1500,
        "pagePerDisplay": 1000,
        "_": int(time.time() * 1000),  # fresh timestamp each call
    }


def find_records(obj):
    if isinstance(obj, list):
        if obj and isinstance(obj[0], dict) and "agmId" in obj[0]:
            return obj
        for value in obj:
            result = find_records(value)
            if result is not None:
                return result
    elif isinstance(obj, dict):
        if "agmId" in obj:
            return [obj]
        for value in obj.values():
            result = find_records(value)
            if result is not None:
                return result
    return None


def load_existing_sn():
    """Return {agmId: sn} from the previous result.json, if it exists."""
    if not os.path.exists(OUTPUT):
        return {}
    try:
        with open(OUTPUT, encoding="utf-8") as f:
            old = json.load(f)
        return {r["agmId"]: r["sn"] for r in old if "agmId" in r and "sn" in r}
    except (json.JSONDecodeError, KeyError, TypeError):
        return {}


def fetch_json():
    last_error = None
    for attempt in range(1, RETRIES + 1):
        try:
            response = requests.get(
                URL, params=build_params(), headers=HEADERS, timeout=60
            )
            print(f"[attempt {attempt}] Status: {response.status_code}")
            print(f"[attempt {attempt}] Content-Type: {response.headers.get('Content-Type')}")
            response.raise_for_status()
            return response.json()
        except Exception as exc:  # network error, bad status, bad JSON
            last_error = exc
            print(f"[attempt {attempt}] Failed: {exc}")
            if "response" in locals() and response is not None:
                print(f"[attempt {attempt}] Body start: {response.text[:300]}")
            time.sleep(5 * attempt)
    raise SystemExit(f"All {RETRIES} attempts failed: {last_error}")


def main():
    data = fetch_json()
    records = find_records(data) or []
    print(f"Records found in API response: {len(records)}")

    if not records:
        raise SystemExit("No records found - keeping existing result.json")

    sn_map = load_existing_sn()
    next_sn = max(sn_map.values(), default=0) + 1
    new_count = 0

    result = []
    for item in records:
        agm_id = item.get("agmId")
        if agm_id in sn_map:
            sn = sn_map[agm_id]       # keep the old number
        else:
            sn = next_sn              # new record gets the next number
            sn_map[agm_id] = sn
            next_sn += 1
            new_count += 1

        row = {field: item.get(field) for field in FIELDS}
        row["sn"] = sn
        result.append(row)

    with open(OUTPUT, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=4, ensure_ascii=False)

    # Written on every run so each run leaves a visible commit
    stamp = time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime())
    with open(LAST_RUN, "w", encoding="utf-8") as f:
        f.write(f"{stamp} | total={len(result)} | new={new_count}\n")

    print(f"Saved {len(result)} records ({new_count} new)")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:
        print(f"Unexpected error: {exc}")
        sys.exit(1)
