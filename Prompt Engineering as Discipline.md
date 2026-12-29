# Grounded vs ungrounded

## Prompt 1 (ungrounded)
```text
Write a query that finds our top 5 customers by total lifetime spend, and includes how many distinct product categories each of them has bought from.
```
### Output 1 (SIMULATED)
Written by Claude, which had already seen the schema. It illustrates likely guesses and is not a blind model run.
```sql
SELECT c.customer_name, SUM(o.total_amount) AS lifetime_spend,
       COUNT(DISTINCT p.category) AS categories
FROM customers c
JOIN orders o ON o.customer_id = c.id
JOIN order_items oi ON oi.order_id = o.id
JOIN products p ON p.id = oi.product_id
GROUP BY c.customer_name
ORDER BY lifetime_spend DESC LIMIT 5;
```

## Prompt 2 (grounded)
```text
Write a query that finds our top 5 customers by total lifetime spend, and includes how many distinct product categories each of them has bought from.

Use only the tables and columns in this schema. If something needed is missing, say so instead of inventing it.

create table customers (customer_id integer primary key, name varchar, region varchar, signup_date date);
create table products (product_id integer primary key, name varchar, category varchar, unit_price_cents integer);
create table orders (order_id integer primary key, customer_id integer references customers(customer_id), order_date date, status varchar); -- 'placed','shipped','cancelled','returned'
create table order_items (order_id integer references orders(order_id), product_id integer references products(product_id), quantity integer, unit_price_cents integer); -- price at time of order
```
### Output 2
Written by Claude in the same chat as the task, not in a fresh session.
```sql
SELECT c.customer_id, c.name,
       SUM(oi.quantity * oi.unit_price_cents) / 100.0 AS lifetime_spend,
       COUNT(DISTINCT p.category) AS distinct_categories
FROM customers c
JOIN orders o       ON o.customer_id = c.customer_id
JOIN order_items oi ON oi.order_id = o.order_id
JOIN products p     ON p.product_id = oi.product_id
WHERE o.status IN ('placed','shipped')
GROUP BY c.customer_id, c.name
ORDER BY lifetime_spend DESC, c.customer_id
LIMIT 5;
```

## Written diff and observations
Both queries were run on a small SQLite sample built from the schema.

| Point | Ungrounded (simulated) | Grounded |
|---|---|---|
| Runs | No: `no such column: c.customer_name` | Yes |
| Column names | Guesses `customer_name`, `id`, `total_amount` | Uses schema names |
| Spend | Sums an order total after joining line items, which would repeat it per item | `quantity * unit_price_cents` per line |
| Order status | No filter, so cancelled and returned orders count | Only placed and shipped |
| Grouping | By name, merging customers who share one | By `customer_id` and name |

Observation: in this illustration, grounding fixes the names. The status rule is still a business assumption that the schema alone does not settle.
