with base as (
  select * from {{ ref('stg_flights') }}
),
winsor as (
  select
    *,
    greatest(least(coalesce(dep_delay,0), 300), -60) as dep_delay_clamped,
    greatest(least(coalesce(arr_delay,0), 300), -60) as arr_delay_clamped,
    case when coalesce(dep_delay,0) >= 15 then 1 else 0 end as delayed_15
  from base
)
select * from winsor
