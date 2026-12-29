# Schema-first vs shortcut MCP tool sequences

## Question

What is the average order value, broken down by the customer's region?

## Setup and assumptions

The provided mcp_tools.json describes the three available tools but does not identify or configure a running MCP server or connected warehouse. Therefore I implemented and executed local equivalents of list_tables, get_schema and run_query against the same disposable SQLite database. The calls and results below are actual recorded mock tool executions, not fabricated output or a live MCP protocol trace. The database was opened in read-only mode for both sequences.

The synthetic dataset contains four customers and six orders. Each order has one customer and one order value. Average order value means the arithmetic mean per order, not per customer. Values are illustrative currency units. The fixture deliberately contains a misleading orders.region field representing shipping destination, distinct from the customer region. This allows the shortcut to succeed syntactically but answer a different business question.

## Sequence 1 — correct, schema-first

Forced order: list_tables → get_schema(customers) → get_schema(orders) → run_query.

### Call 1: list_tables

Actual arguments:

```json
{}
```

Actual response:

```json
[
  "customers",
  "orders"
]
```

### Call 2: get_schema

Actual arguments:

```json
{
  "table": "customers"
}
```

Actual response:

```json
[
  {
    "column": "customer_id",
    "type": "INTEGER"
  },
  {
    "column": "CustomerRegionCode",
    "type": "TEXT"
  }
]
```

### Call 3: get_schema

Actual arguments:

```json
{
  "table": "orders"
}
```

Actual response:

```json
[
  {
    "column": "order_id",
    "type": "INTEGER"
  },
  {
    "column": "customer_id",
    "type": "INTEGER"
  },
  {
    "column": "order_value",
    "type": "INTEGER"
  },
  {
    "column": "region",
    "type": "TEXT",
    "meaning": "Shipping destination region (fixture metadata)"
  }
]
```

### Call 4: run_query

Actual SQL argument:

```sql
SELECT c."CustomerRegionCode" AS region,
       ROUND(AVG(o.order_value), 2) AS average_order_value
FROM orders AS o
JOIN customers AS c ON o.customer_id = c.customer_id
GROUP BY c."CustomerRegionCode"
ORDER BY region;
```

Actual response:

```json
[
  {
    "region": "North",
    "average_order_value": 116.67
  },
  {
    "region": "South",
    "average_order_value": 200.0
  },
  {
    "region": "West",
    "average_order_value": 400.0
  }
]
```

The schema reveals the exact spelling and casing of the customer region column: customers."CustomerRegionCode". It also identifies the order value field and join key. The query explicitly uses the discovered customer column rather than the similarly named order-level field.

### Final answer — correct

| Customer region | Average order value |
| --- | ---: |
| North | 116.67 |
| South | 200.00 |
| West | 400.00 |

## Sequence 2 — shortcut, no schema inspection

Forced order: run_query only. Neither list_tables nor get_schema was invoked for this sequence. The shortcut guessed that an unqualified region column represents customer region.

### Call 1: run_query

Actual SQL argument:

```sql
SELECT region,
       ROUND(AVG(o.order_value), 2) AS average_order_value
FROM orders AS o
JOIN customers AS c ON o.customer_id = c.customer_id
GROUP BY region
ORDER BY region;
```

Actual response:

```json
[
  {
    "region": "North",
    "average_order_value": 250.0
  },
  {
    "region": "South",
    "average_order_value": 75.0
  },
  {
    "region": "West",
    "average_order_value": 250.0
  }
]
```

### Final answer — incorrect

The shortcut would incorrectly report the following as average order value by customer region:

| Claimed customer region | Average order value |
| --- | ---: |
| North | 250.00 |
| South | 75.00 |
| West | 250.00 |

These numbers are actual SQL results, but they describe shipping destination region, not customer region. The answer is intentionally labeled incorrect.

## Comparison and root cause

| Region | Schema-first (customer region) | Shortcut (shipping region) |
| --- | ---: | ---: |
| North | 116.67 | 250.00 |
| South | 200.00 | 75.00 |
| West | 400.00 | 250.00 |

The shortcut produced the wrong answer because it assumed the column name and meaning. The SQL engine resolved the unqualified region reference to orders.region, which is a valid column with the wrong business meaning. No exception was raised. The schema-first sequence discovered and explicitly qualified the correct column, customers."CustomerRegionCode". SQLite itself is not case-sensitive for ordinary identifiers, so the demonstration is about obtaining and retaining the exact identifier from metadata, rather than claiming that SQLite enforces case sensitivity.

A successful query is not proof of business correctness. Inspect live schema and relevant column semantics before generating SQL; qualify join columns and grouping attributes. If schema metadata does not establish a column's business meaning, consult documentation or ask for clarification rather than guessing.

## Independent verification using fixture data

Customers:

| customer_id | CustomerRegionCode |
| ---: | --- |
| 1 | North |
| 2 | South |
| 3 | North |
| 4 | West |

Orders:

| order_id | customer_id | order_value | region (shipping) |
| ---: | ---: | ---: | --- |
| 101 | 1 | 100 | South |
| 102 | 1 | 200 | North |
| 103 | 2 | 300 | North |
| 104 | 2 | 100 | West |
| 105 | 3 | 50 | South |
| 106 | 4 | 400 | West |

Correct customer grouping:
- North: (100 + 200 + 50) / 3 = 116.67 (rounded).
- South: (300 + 100) / 2 = 200.00.
- West: 400 / 1 = 400.00.

Shortcut shipping grouping:
- North: (200 + 300) / 2 = 250.00.
- South: (100 + 50) / 2 = 75.00.
- West: (100 + 400) / 2 = 250.00.

Both result arrays were checked against these expected values using Python assertions and passed. Thus the two successful tool executions returned different, verifiable results, and only the first answers the original question.

## Reproduce the mock experiment

Copy the Python script below into a temporary file and execute it using Python 3. It uses only the standard library; it creates a disposable local fixture and opens it read-only for tool calls. It does not connect to a real MCP server.

```python
import sqlite3, json
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory() as tmp:
    path = Path(tmp)/"warehouse.db"
    setup = sqlite3.connect(path)
    setup.executescript("""
    CREATE TABLE customers (
        customer_id INTEGER PRIMARY KEY,
        "CustomerRegionCode" TEXT NOT NULL
    );
    CREATE TABLE orders (
        order_id INTEGER PRIMARY KEY,
        customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
        order_value INTEGER NOT NULL,
        region TEXT NOT NULL
    );
    INSERT INTO customers VALUES
        (1, 'North'), (2, 'South'), (3, 'North'), (4, 'West');
    INSERT INTO orders VALUES
        (101,1,100,'South'), (102,1,200,'North'),
        (103,2,300,'North'), (104,2,100,'West'),
        (105,3,50,'South'), (106,4,400,'West');
    """)
    setup.close()
    db = sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    trace = []

    def call(name, **args):
        if name == "list_tables":
            result = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        elif name == "get_schema":
            result = [dict(column=r[1], type=r[2]) for r in db.execute("SELECT * FROM pragma_table_info(?)", (args["table"],))]
            if args["table"] == "orders":
                for r in result:
                    if r["column"] == "region":
                        r["meaning"] = "Shipping destination region (fixture metadata)"
        elif name == "run_query":
            result = [dict(r) for r in db.execute(args["sql"])]
        else:
            raise ValueError(name)
        trace.append({"tool":name,"arguments":args,"result":result})
        return result

    call("list_tables")
    call("get_schema", table="customers")
    call("get_schema", table="orders")
    correct = call("run_query",sql="""SELECT c."CustomerRegionCode" AS region,
       ROUND(AVG(o.order_value), 2) AS average_order_value
FROM orders AS o
JOIN customers AS c ON o.customer_id = c.customer_id
GROUP BY c."CustomerRegionCode"
ORDER BY region;""")
    schema_first = trace[:]
    trace.clear()
    wrong = call("run_query",sql="""SELECT region,
       ROUND(AVG(o.order_value), 2) AS average_order_value
FROM orders AS o
JOIN customers AS c ON o.customer_id = c.customer_id
GROUP BY region
ORDER BY region;""")
    assert correct == [
        {"region":"North","average_order_value":116.67},
        {"region":"South","average_order_value":200.0},
        {"region":"West","average_order_value":400.0}]
    assert wrong == [
        {"region":"North","average_order_value":250.0},
        {"region":"South","average_order_value":75.0},
        {"region":"West","average_order_value":250.0}]
    print(json.dumps({"schema_first":schema_first,"shortcut":trace},indent=2))
    db.close()
```
