select 'customer' as dimension, customer_unique_id as id
from {{ ref('dim_customers') }} where is_current group by 2 having count(*) > 1
union all
select 'product', product_id
from {{ ref('dim_products') }} where is_current group by 2 having count(*) > 1
