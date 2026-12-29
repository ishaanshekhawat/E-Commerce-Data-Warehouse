select cast(strftime(d, '%Y%m%d') as integer) as date_key,
       d::date as date_day,
       year(d)::integer as year,
       quarter(d)::integer as quarter,
       month(d)::integer as month,
       strftime(d, '%B') as month_name,
       date_trunc('month', d)::date as month_start,
       strftime(d, '%A') as day_name,
       isodow(d) in (6, 7) as is_weekend
from generate_series(timestamp '2016-01-01', timestamp '2019-12-31', interval 1 day) as t(d)
