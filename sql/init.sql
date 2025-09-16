create table if not exists raw_flights (
  flight_date date not null,
  op_carrier varchar(8) not null,
  origin varchar(5) not null,
  dest varchar(5) not null,
  dep_time varchar(4),
  arr_time varchar(4),
  dep_delay numeric,
  arr_delay numeric,
  canceled boolean default false,
  cancel_code varchar(2),
  air_time numeric,
  distance numeric,
  load_ts timestamp default now(),
  surrogate_id bigserial primary key
);

create index if not exists idx_raw_flights_date on raw_flights(flight_date);
create index if not exists idx_raw_flights_carrier on raw_flights(op_carrier);
create index if not exists idx_raw_flights_origin on raw_flights(origin);
