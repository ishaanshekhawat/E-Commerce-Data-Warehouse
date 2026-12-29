-- In Metabase: New > SQL query > pick the "Olist" database > paste one query > Save.
-- The suggested chart type is above each query.

-- 1. Total revenue (Number)
select sum(revenue) as revenue from marts.rpt_daily_sales;

-- 2. Total orders (Number)
select sum(orders) as orders from marts.rpt_daily_sales;

-- 3. Average order value (Number)
select round(sum(revenue) / sum(orders), 2) as avg_order_value from marts.rpt_daily_sales;

-- 4. Monthly revenue (Line)
select date_trunc('month', date_day)::date as month, sum(revenue) as revenue
from marts.rpt_daily_sales group by 1 order by 1;

-- 5. Top 10 categories by revenue (Row)
select category, sum(revenue) as revenue
from marts.rpt_category_sales group by 1 order by 2 desc limit 10;

-- 6. Late delivery % by month (Line)
select month_start,
       round(100.0 * sum(late_orders) / sum(delivered_orders), 1) as late_pct
from marts.rpt_delivery_performance group by 1 order by 1;

-- 7. Slowest states (Bar)
select state,
       round(sum(avg_delivery_days * delivered_orders) / sum(delivered_orders), 1) as avg_days
from marts.rpt_delivery_performance group by 1 order by 2 desc limit 10;

-- 8. Review score: late vs on time (Bar)
select delivery, avg_review_score from marts.rpt_review_vs_delivery order by 1;

-- 9. Repeat customers (Pie)
select segment, customers from marts.rpt_repeat_customers order by 1;

-- 10. Orders by current status (Bar)
select order_status, count(*) as orders from marts.fact_orders group by 1 order by 2 desc;
