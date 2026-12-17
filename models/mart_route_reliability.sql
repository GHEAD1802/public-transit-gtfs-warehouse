-- dbt-style model example mirroring the local SQLite reliability mart.

with stop_events as (
    select * from {{ ref('fact_stop_event') }}
),

routes as (
    select * from {{ ref('dim_route') }}
)

select
    r.route_id,
    r.route_short_name,
    count(*) as stop_events,
    round(avg(f.delay_minutes), 2) as avg_delay_minutes,
    round(100.0 * avg(f.is_late), 1) as pct_late_over_5_min
from stop_events f
join routes r on r.route_id = f.route_id
group by r.route_id, r.route_short_name
