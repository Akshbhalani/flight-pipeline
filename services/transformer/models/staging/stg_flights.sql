with src as (
  select
    flight_date::date,
    op_carrier,
    upper(origin) as origin,
    upper(dest) as dest,
    dep_time,
    arr_time,
    dep_delay::numeric,
    arr_delay::numeric,
    canceled,
    cancel_code,
    air_time::numeric,
    distance::numeric
  from raw_flights
  where flight_date is not null
),
enhanced as (
  select
    *,
    extract(year from flight_date)::int as year,
    extract(month from flight_date)::int as month,
    date_part('quarter', flight_date)::int as quarter_num,
    concat(extract(year from flight_date)::int, 'Q', date_part('quarter', flight_date)::int) as flight_quarter
  from src
)
select * from enhanced
