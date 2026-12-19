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
PAGE_SIZE = 500
MAX_PAGES = 40  # safety cap: 40 x 500 = 20,000 records


def build_params(page_no):
    return {
        "stockSymbol": "",
        "sectorCode": "",
        "fiscalYearId": 0,
        "pageNo": page_no,
        "itemsPerPage": PAGE_SIZE,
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


def fetch_page(page_no):
    last_error = None
    for attempt in range(1, RETRIES + 1):
        response = None
        try:
            response = requests.get(
                URL, params=build_params(page_no), headers=HEADERS, timeout=60
            )
            print(f"[page {page_no} try {attempt}] status={response.status_code}")
            response.raise_for_status()
            return response.json()
        except Exception as exc:
            last_error = exc
            print(f"[page {page_no} try {attempt}] failed: {exc}")
            if response is not None:
                print(f"  body start: {response.text[:300]}")
            time.sleep(5 * attempt)
    raise SystemExit(f"Page {page_no} failed after {RETRIES} attempts: {last_error}")


def fetch_all_records():
    all_records = {}  # agmId -> record (dedupes repeated pages)
    for page_no in range(1, MAX_PAGES + 1):
        data = fetch_page(page_no)
        records = find_records(data) or []
        print(f"Page {page_no}: {len(records)} records")

        if not records:
            break

        before = len(all_records)
        for item in records:
            all_records[item.get("agmId")] = item

        # Same page returned again (API ignores pageNo) -> stop
        if len(all_records) == before:
            print("No new records on this page; stopping.")
            break

        # Last page is shorter than the page size
        if len(records) < PAGE_SIZE:
            break

    return list(all_records.values())


def main():
    records = fetch_all_records()
    print(f"Total unique records fetched: {len(records)}")

    if not records:
        raise SystemExit("No records found - keeping existing result.json")

    # Diagnostics: shows ordering and the newest items
    ids = [r.get("agmId") for r in records if isinstance(r.get("agmId"), int)]
    if ids:
        print(f"agmId range: min={min(ids)} max={max(ids)}")
    print("First record:", records[0].get("stockSymbol"), records[0].get("agmDateBS"))
    print("Last record:", records[-1].get("stockSymbol"), records[-1].get("agmDateBS"))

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
