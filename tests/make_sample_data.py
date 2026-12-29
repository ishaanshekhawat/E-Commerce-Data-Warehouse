"""Write small fake CSVs with the same file names and columns as Olist.

For CI and quick tests only. Usage: python tests/make_sample_data.py <folder>
"""
import csv
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

rng = random.Random(42)


def uid(prefix, i):
    return f"{prefix}{i:08d}"


def fmt(ts):
    return ts.strftime("%Y-%m-%d %H:%M:%S") if ts else ""


def write(folder, name, header, rows):
    with open(folder / name, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def main(folder: Path, n_orders: int = 2000):
    folder.mkdir(parents=True, exist_ok=True)
    if (folder / "olist_orders_dataset.csv").exists():
        sys.exit(f"{folder} already has data; refusing to overwrite it")

    categories = [("cama_mesa_banho", "bed_bath_table"), ("esporte_lazer", "sports_leisure"),
                  ("informatica", "computers"), ("brinquedos", "toys")]
    cities = [("01001", "sao paulo", "SP"), ("20010", "rio de janeiro", "RJ"),
              ("30110", "belo horizonte", "MG")]
    products = [uid("prod", i) for i in range(100)]
    sellers = [uid("sell", i) for i in range(20)]
    people = [uid("person", i) for i in range(1500)]

    orders, items, payments, reviews, customers = [], [], [], [], []
    start = datetime(2017, 1, 1)
    for i in range(n_orders):
        oid, cid = uid("order", i), uid("cust", i)
        bought = start + timedelta(minutes=rng.randrange(0, 600 * 24 * 60))
        status = rng.choices(["delivered", "shipped", "canceled", "invoiced"], [90, 5, 3, 2])[0]
        approved = bought + timedelta(hours=rng.randrange(1, 48))
        shipped = approved + timedelta(days=rng.randrange(1, 5))
        delivered = shipped + timedelta(days=rng.randrange(1, 15))
        estimated = (bought + timedelta(days=15)).replace(hour=0, minute=0, second=0)
        if status in ("canceled", "invoiced"):
            shipped = delivered = None
        elif status == "shipped":
            delivered = None
        orders.append([oid, cid, status, fmt(bought), fmt(approved), fmt(shipped),
                       fmt(delivered), fmt(estimated)])
        customers.append([cid, rng.choice(people), *rng.choice(cities)])
        total = 0.0
        for n in range(1, rng.choices([1, 2, 3], [80, 15, 5])[0] + 1):
            price, freight = round(rng.uniform(10, 300), 2), round(rng.uniform(5, 30), 2)
            total += price + freight
            items.append([oid, n, rng.choice(products), rng.choice(sellers),
                          fmt(bought + timedelta(days=6)), price, freight])
        payments.append([oid, 1, rng.choice(["credit_card", "boleto", "voucher"]),
                         rng.randrange(1, 6), round(total, 2)])
        created = (delivered or bought + timedelta(days=20)).replace(hour=0, minute=0, second=0)
        reviews.append([uid("rev", i), oid, rng.randrange(1, 6), "", 'good, "fast"\nthanks',
                        fmt(created), fmt(created + timedelta(days=1))])

    write(folder, "olist_orders_dataset.csv",
          ["order_id", "customer_id", "order_status", "order_purchase_timestamp",
           "order_approved_at", "order_delivered_carrier_date",
           "order_delivered_customer_date", "order_estimated_delivery_date"], orders)
    write(folder, "olist_order_items_dataset.csv",
          ["order_id", "order_item_id", "product_id", "seller_id", "shipping_limit_date",
           "price", "freight_value"], items)
    write(folder, "olist_order_payments_dataset.csv",
          ["order_id", "payment_sequential", "payment_type", "payment_installments",
           "payment_value"], payments)
    write(folder, "olist_order_reviews_dataset.csv",
          ["review_id", "order_id", "review_score", "review_comment_title",
           "review_comment_message", "review_creation_date", "review_answer_timestamp"], reviews)
    write(folder, "olist_customers_dataset.csv",
          ["customer_id", "customer_unique_id", "customer_zip_code_prefix", "customer_city",
           "customer_state"], customers)
    write(folder, "olist_products_dataset.csv",
          ["product_id", "product_category_name", "product_name_lenght",
           "product_description_lenght", "product_photos_qty", "product_weight_g",
           "product_length_cm", "product_height_cm", "product_width_cm"],
          [[p, rng.choice(categories)[0] if i % 25 else "", 40, 500, 2, 700, 20, 10, 15]
           for i, p in enumerate(products)])
    write(folder, "olist_sellers_dataset.csv",
          ["seller_id", "seller_zip_code_prefix", "seller_city", "seller_state"],
          [[s, *rng.choice(cities)] for s in sellers])
    write(folder, "product_category_name_translation.csv",
          ["product_category_name", "product_category_name_english"], categories)
    print(f"Sample data written to {folder}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(Path(sys.argv[1]))
