select order_id, customer_id, status, event_ts, estimated_delivery_ts,
       _load_date, _ingested_at,
       _load_date > event_ts::date as arrived_late,
       case status
           when 'created' then 1
           when 'approved' then 2
           when 'processing' then 3
           when 'invoiced' then 4
           when 'shipped' then 5
           when 'delivered' then 6
           else 7  -- canceled / unavailable are final
       end as status_rank
from {{ source('raw', 'order_events') }}
qualify row_number() over (partition by order_id, status order by _ingested_at desc) = 1
