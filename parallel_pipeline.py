import time
from concurrent.futures import ThreadPoolExecutor


def enrich_customer_region(customers: list) -> list:
    time.sleep(1)
    for c in customers:
        c["region_enriched"] = True
    return customers


def enrich_product_category(products: list) -> list:
    time.sleep(1)
    for p in products:
        p["category_enriched"] = True
    return products


def flag_high_value_orders(orders: list, customers: list) -> list:
    time.sleep(1)
    for o in orders:
        o["flagged"] = any(c.get("region_enriched") for c in customers)
    return orders


def run_pipeline(customers, products, orders):
    with ThreadPoolExecutor(max_workers=2) as executor:
        customer_future = executor.submit(enrich_customer_region, customers)
        product_future = executor.submit(enrich_product_category, products)

        # Order flagging depends on enriched customers.
        customers = customer_future.result()
        orders = flag_high_value_orders(orders, customers)

        # Product enrichment is independent of both other steps.
        products = product_future.result()

    return customers, products, orders
