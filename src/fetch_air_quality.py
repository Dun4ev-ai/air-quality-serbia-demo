#!/usr/bin/env python3
"""Fetch current air-quality measurements from Serbia Open Data API and build a compact summary."""

from __future__ import annotations

import json
import urllib.request
from collections import defaultdict
from pathlib import Path

BASE_URL = "https://opendata.kosava.cloud"
ORG_ID = 10  # Gradski zavod za javno zdravlje Beograd
OUT_DIR = Path(__file__).resolve().parents[1] / "data"
COMPONENTS_OF_INTEREST = {1, 5, 7, 8, 6001}  # SO2, PM10, NO2, O3, PM2.5 (provider-specific ids)


def fetch_json(path: str):
    with urllib.request.urlopen(f"{BASE_URL}{path}") as response:
        return json.load(response)


def index_by(items, key):
    return {item[key]: item for item in items}


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    organizations = fetch_json("/organizations")
    stations = fetch_json(f"/{ORG_ID}/stations")
    components = fetch_json("/components")
    measurements = fetch_json(f"/{ORG_ID}/measurements/last_hour")

    org = next(item for item in organizations if item["id"] == ORG_ID)
    station_index = index_by(stations, "id")
    component_index = index_by(components, "id")

    rows = []
    grouped = defaultdict(dict)

    for item in measurements:
        station = station_index.get(item["k_station_id"])
        component = component_index.get(item["k_component_id"])
        if not station or not component:
            continue

        row = {
            "date": item["k_date"],
            "time": item["k_time"],
            "station_id": item["k_station_id"],
            "station_name": station["k_name"],
            "station_type": station.get("aq_stationclassification"),
            "lat": station.get("k_latitude_d"),
            "lon": station.get("k_longitude_d"),
            "component_id": item["k_component_id"],
            "component": component["k_short_name"],
            "component_name": component["k_name"],
            "unit": component["k_unit"],
            "value": item["k_aop_value"],
        }
        rows.append(row)
        if item["k_component_id"] in COMPONENTS_OF_INTEREST:
            grouped[row["station_name"]][row["component"]] = row["value"]

    payload = {
        "source": BASE_URL,
        "organization": org,
        "stations_count": len(stations),
        "measurements_count": len(rows),
        "rows": rows,
        "station_snapshot": grouped,
    }

    (OUT_DIR / "belgrade_last_hour.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    lines = []
    lines.append(f"# Air quality snapshot for {org['k_name']}")
    lines.append("")
    lines.append(f"- Source: {BASE_URL}")
    lines.append(f"- Stations: {len(stations)}")
    lines.append(f"- Measurements fetched: {len(rows)}")
    if rows:
        lines.append(f"- Timestamp: {rows[0]['date']} {rows[0]['time']}")
    lines.append("")
    lines.append("## Sample stations")
    lines.append("")
    for station_name, values in list(grouped.items())[:8]:
        parts = []
        for name, value in values.items():
            if value is None:
                parts.append(f"{name}=n/a")
            else:
                parts.append(f"{name}={value:.2f}")
        lines.append(f"- {station_name}: " + ", ".join(parts))

    (OUT_DIR / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"Saved {len(rows)} measurements to {OUT_DIR / 'belgrade_last_hour.json'}")
    print(f"Saved summary to {OUT_DIR / 'summary.md'}")


if __name__ == "__main__":
    main()
