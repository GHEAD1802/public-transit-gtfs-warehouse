# Public Transit GTFS Warehouse

Independent personal portfolio project using synthetic data for an imaginary city network. It ingests GTFS-style routes, stops, trips, and stop times, joins scheduled arrivals to observed vehicle arrivals, and builds delay/reliability marts.

## Industry problem

Transit agencies need to know which routes and stops create delay hotspots, not just whether vehicles moved. This project turns schedule-versus-observed arrivals into route reliability and stop-delay marts for service planning.

## Architecture

```mermaid
flowchart LR
    A[GTFS-style CSV files] --> B[Validate and load dimensions]
    C[Observed vehicle arrivals] --> D[Join to scheduled stop times]
    B --> E[(SQLite warehouse)]
    D --> E
    E --> F[mart_route_reliability]
    E --> G[mart_stop_delays]
    F --> H[JSON reliability report]
    G --> H
```

## Demonstrates

- Transit reference-data modelling
- Schedule-versus-observed event joins
- Delay and late-arrival metrics
- Route and stop reliability marts
- Deterministic local tests

## Run

```bash
python3 src/pipeline.py
python3 -m unittest discover -s tests -v
```

Outputs: `output/transit_warehouse.sqlite` and `output/reliability_report.json`.

Modern portfolio layer: dbt-style model/test files in `models/`, GitHub Actions CI, and a Dockerfile. The local core runs with Python + SQLite.
