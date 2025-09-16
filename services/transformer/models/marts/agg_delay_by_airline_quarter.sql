with f as (select * from {{ ref('fct_flights') }}),
dim as (select * from {{ ref('dim_airline') }})
select
  f.op_carrier,
  coalesce(dim.airline_name, f.op_carrier) as airline_name,
  f.flight_quarter,
  avg(f.dep_delay_clamped) as dep_delay_avg,
  avg(f.arr_delay_clamped) as arr_delay_avg,
  percentile_cont(0.95) within group (order by f.dep_delay_clamped) as dep_delay_p95,
  count(*) as flights_n,
  sum(case when canceled then 1 else 0 end) as canceled_n
from f
left join dim on dim.op_carrier = f.op_carrier
group by 1,2,3
order by 1,3
