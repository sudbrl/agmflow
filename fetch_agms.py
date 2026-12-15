import json
import time

import requests

URL = "https://nepalipaisa.com/api/GetAgms"

PARAMS = {
    "stockSymbol": "",
    "sectorCode": "",
    "fiscalYearId": 0,
    "pageNo": 1,
    "itemsPerPage": 1500,
    "pagePerDisplay": 1000,
    "_": int(time.time() * 1000),  # fresh timestamp each run
}

HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Referer": "https://nepalipaisa.com/agm",
    "Accept": "application/json, text/plain, */*",
    "X-Requested-With": "XMLHttpRequest",
}

FIELDS = [
    "sn", "companyId", "stockSymbol",
    "fiscalYearBS", "fileName",
    "type", "agmName", "agenda",
    "agmDateBS", "bookCloseDateBS",
    "isActive",
]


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


def main():
    response = requests.get(URL, params=PARAMS, headers=HEADERS, timeout=60)
    response.raise_for_status()

    records = find_records(response.json()) or []

    # Don't overwrite good data with an empty result
    if not records:
        raise SystemExit("No records found - keeping existing result.json")

    result = [
        {field: (i if field == "sn" else item.get(field)) for field in FIELDS}
        for i, item in enumerate(records, 1)
    ]

    with open("result.json", "w", encoding="utf-8") as f:
        json.dump(result, f, indent=4, ensure_ascii=False)

    print(f"Saved {len(result)} records")


if __name__ == "__main__":
    main()
