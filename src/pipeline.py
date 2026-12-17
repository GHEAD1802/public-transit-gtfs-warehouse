# GTFS-style public transit ingestion and reliability marts.
# Synthetic data for an imaginary city network. No real agency feed is used.

from __future__ import annotations

import argparse
import csv
import json
import sqlite3
from datetime import datetime
from pathlib import Path


TABLES = {
    "routes": ["route_id", "route_short_name", "route_long_name", "route_type"],
    "stops": ["stop_id", "stop_name", "stop_lat", "stop_lon"],
    "trips": ["trip_id", "route_id", "service_id", "direction_id"],
    "stop_times": ["trip_id", "stop_id", "stop_sequence", "scheduled_arrival"],
    "vehicle_positions": ["trip_id", "stop_id", "observed_arrival", "vehicle_id"],
}


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def delay_minutes(scheduled: str, observed: str) -> float:
    fmt = "%Y-%m-%dT%H:%M:%S"
    delta = datetime.strptime(observed, fmt) - datetime.strptime(scheduled, fmt)
    return round(delta.total_seconds() / 60, 2)


def build_warehouse(data_dir: Path, db_path: Path) -> dict:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    loaded = {}
    with sqlite3.connect(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE dim_route (
                route_id TEXT PRIMARY KEY,
                route_short_name TEXT,
                route_long_name TEXT,
                route_type TEXT
            );
            CREATE TABLE dim_stop (
                stop_id TEXT PRIMARY KEY,
                stop_name TEXT,
                stop_lat REAL,
                stop_lon REAL
            );
            CREATE TABLE dim_trip (
                trip_id TEXT PRIMARY KEY,
                route_id TEXT REFERENCES dim_route(route_id),
                service_id TEXT,
                direction_id INTEGER
            );
            CREATE TABLE fact_stop_event (
                trip_id TEXT,
                route_id TEXT,
                stop_id TEXT,
                stop_sequence INTEGER,
                scheduled_arrival TEXT,
                observed_arrival TEXT,
                vehicle_id TEXT,
                delay_minutes REAL,
                is_late INTEGER,
                PRIMARY KEY (trip_id, stop_id)
            );
            CREATE VIEW mart_route_reliability AS
            SELECT
                r.route_id,
                r.route_short_name,
                COUNT(*) AS stop_events,
                ROUND(AVG(f.delay_minutes), 2) AS avg_delay_minutes,
                ROUND(MAX(f.delay_minutes), 2) AS max_delay_minutes,
                ROUND(100.0 * AVG(f.is_late), 1) AS pct_late_over_5_min
            FROM fact_stop_event f
            JOIN dim_route r ON r.route_id = f.route_id
            GROUP BY r.route_id, r.route_short_name;
            CREATE VIEW mart_stop_delays AS
            SELECT
                s.stop_id,
                s.stop_name,
                COUNT(*) AS arrivals,
                ROUND(AVG(f.delay_minutes), 2) AS avg_delay_minutes,
                ROUND(100.0 * AVG(f.is_late), 1) AS pct_late_over_5_min
            FROM fact_stop_event f
            JOIN dim_stop s ON s.stop_id = f.stop_id
            GROUP BY s.stop_id, s.stop_name;
            """
        )

        routes = read_csv(data_dir / "routes.csv")
        stops = read_csv(data_dir / "stops.csv")
        trips = read_csv(data_dir / "trips.csv")
        stop_times = read_csv(data_dir / "stop_times.csv")
        positions = read_csv(data_dir / "vehicle_positions.csv")

        conn.executemany(
            "INSERT INTO dim_route VALUES (?, ?, ?, ?)",
            [(r["route_id"], r["route_short_name"], r["route_long_name"], r["route_type"]) for r in routes],
        )
        conn.executemany(
            "INSERT INTO dim_stop VALUES (?, ?, ?, ?)",
            [(s["stop_id"], s["stop_name"], float(s["stop_lat"]), float(s["stop_lon"])) for s in stops],
        )
        conn.executemany(
            "INSERT INTO dim_trip VALUES (?, ?, ?, ?)",
            [(t["trip_id"], t["route_id"], t["service_id"], int(t["direction_id"])) for t in trips],
        )

        trip_route = {trip["trip_id"]: trip["route_id"] for trip in trips}
        scheduled = {
            (row["trip_id"], row["stop_id"]): row for row in stop_times
        }
        facts = []
        for position in positions:
            schedule = scheduled.get((position["trip_id"], position["stop_id"]))
            if schedule is None:
                continue
            delay = delay_minutes(schedule["scheduled_arrival"], position["observed_arrival"])
            facts.append(
                (
                    position["trip_id"],
                    trip_route[position["trip_id"]],
                    position["stop_id"],
                    int(schedule["stop_sequence"]),
                    schedule["scheduled_arrival"],
                    position["observed_arrival"],
                    position["vehicle_id"],
                    delay,
                    1 if delay > 5 else 0,
                )
            )
        conn.executemany("INSERT INTO fact_stop_event VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", facts)
        loaded = {
            "routes": len(routes),
            "stops": len(stops),
            "trips": len(trips),
            "stop_events": len(facts),
        }
    return loaded


def query_rows(db_path: Path, view: str) -> list[dict]:
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        return [dict(row) for row in conn.execute(f"SELECT * FROM {view} ORDER BY 1")]


def run(root: Path) -> dict:
    db_path = root / "output/transit_warehouse.sqlite"
    loaded = build_warehouse(root / "data", db_path)
    result = {
        "loaded": loaded,
        "route_reliability": query_rows(db_path, "mart_route_reliability"),
        "stop_delays": query_rows(db_path, "mart_stop_delays"),
    }
    (root / "output/reliability_report.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    print(json.dumps(run(args.root), indent=2))


if __name__ == "__main__":
    main()
