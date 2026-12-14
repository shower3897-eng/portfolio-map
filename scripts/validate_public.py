"""Validate public data without logging holdings or workbook inputs."""
import datetime
import json
import math
import sys


def validate(data):
    allowed = {"asOfDate", "previousTradingDate", "updatedAt", "holdingsUpdatedAt", "holdingsSourceModifiedAt", "items"}
    assert set(data) <= allowed
    assert {"asOfDate", "previousTradingDate", "updatedAt", "holdingsUpdatedAt", "items"} <= set(data)
    assert datetime.date.fromisoformat(data["previousTradingDate"]) < datetime.date.fromisoformat(data["asOfDate"])
    for key in ("updatedAt", "holdingsUpdatedAt"):
        assert datetime.datetime.fromisoformat(data[key].replace("Z", "+00:00")).tzinfo is not None
    assert isinstance(data["items"], list) and data["items"]
    names = set()
    for item in data["items"]:
        assert set(item) == {"name", "weight", "dailyChange", "holdingReturn", "quantity", "purchasePrice"}
        assert isinstance(item["name"], str) and 0 < len(item["name"]) <= 40 and item["name"] not in names
        names.add(item["name"])
        for key in ("weight", "dailyChange", "holdingReturn", "quantity", "purchasePrice"):
            value = item[key]
            if value is None:
                assert key != "weight"
            else:
                assert isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
        assert item["weight"] > 0
        if item["name"] == "현금성":
            assert all(item[k] is None for k in ("dailyChange", "holdingReturn", "quantity", "purchasePrice"))
        else:
            assert all(isinstance(item[k], (int, float)) and not isinstance(item[k], bool)
                       and math.isfinite(item[k]) and item[k] > 0 for k in ("quantity", "purchasePrice"))
    assert abs(sum(x["weight"] for x in data["items"]) - 100) < .000001


if __name__ == "__main__":
    try:
        with open(sys.argv[1], encoding="utf-8") as f:
            validate(json.load(f))
        print("Public snapshot validated.")
    except Exception:
        print("public_schema_invalid")
        raise SystemExit(1)

