import os  # add at the top with the other imports

FIELDS = [
    "sn", "agmId", "companyId", "stockSymbol",
    "fiscalYearBS", "fileName",
    "type", "agmName", "agenda",
    "agmDateBS", "bookCloseDateBS",
    "isActive",
]

OUTPUT = "result.json"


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


def main():
    response = requests.get(URL, params=PARAMS, headers=HEADERS, timeout=60)
    response.raise_for_status()

    records = find_records(response.json()) or []

    if not records:
        raise SystemExit("No records found - keeping existing result.json")

    sn_map = load_existing_sn()
    next_sn = max(sn_map.values(), default=0) + 1

    result = []
    for item in records:
        agm_id = item.get("agmId")
        if agm_id in sn_map:
            sn = sn_map[agm_id]          # keep the old number
        else:
            sn = next_sn                  # new record gets the next number
            sn_map[agm_id] = sn
            next_sn += 1

        row = {field: item.get(field) for field in FIELDS}
        row["sn"] = sn
        result.append(row)

    with open(OUTPUT, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=4, ensure_ascii=False)

    print(f"Saved {len(result)} records")


if __name__ == "__main__":
    main()
