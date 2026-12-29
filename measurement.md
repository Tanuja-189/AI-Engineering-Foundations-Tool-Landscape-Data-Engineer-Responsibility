# Parallel Pipeline Measurement

## Dependency analysis

- enrich_customer_region(customers) and enrich_product_category(products) are independent. They operate on separate lists and can run concurrently.
- flag_high_value_orders(orders, customers) depends on the output of enrich_customer_region. It must not start before customer enrichment completes, because it reads the region_enriched flag.
- Order flagging does not depend on product enrichment, so it can start as soon as the enriched customer result is available.

## Redesigned pipeline

A ThreadPoolExecutor runs customer and product enrichment concurrently. Calling customer_future.result() establishes the dependency barrier before order flagging. The product result is collected before returning all three outputs. Threads suit the simulated waiting/API calls; this assumes the input lists do not share mutable records across independent steps.

Sequential critical path: 1 + 1 + 1 = 3 seconds.
Parallel critical path: max(1 + 1, 1) = 2 seconds, excluding overhead.

## Actual timing

Measured three runs of each pipeline using time.perf_counter(). Each run received a fresh deep copy of the same input fixture. All three returned outputs matched the original pipeline exactly.

| Trial | Sequential (seconds) | Parallel (seconds) |
|---|---:|---:|
| 1 | 3.000393 | 2.001570 |
| 2 | 3.000401 | 2.000882 |
| 3 | 3.000477 | 2.000804 |
| Mean | 3.000423 | 2.001085 |

- Average time saved: 0.999338 seconds.
- Runtime reduction: 33.31%.
- Speedup: 1.50x.

Formula: runtime reduction = (sequential time - parallel time) / sequential time × 100.

## Step deliberately not parallelized with its prerequisite

flag_high_value_orders was NOT run concurrently with enrich_customer_region. Doing so could read customers before they are enriched and produce incorrect flags. Instead, customer_future.result() is called first. The order step can still overlap with independent product enrichment if the latter is not finished.

The original flagging logic was preserved exactly; I did not change its business rule. The benchmark measures simulated one-second waits, not real API costs or production speed.

## Reproduce the benchmark

Save parallel_pipeline.py in the same directory as a script containing the following code and run it with Python 3.

```python
import copy
import statistics
import time
from parallel_pipeline import (
    enrich_customer_region, enrich_product_category,
    flag_high_value_orders, run_pipeline
)

def sequential(customers, products, orders):
    customers = enrich_customer_region(customers)
    products = enrich_product_category(products)
    orders = flag_high_value_orders(orders, customers)
    return customers, products, orders

fixture = ([{"id": 1}, {"id": 2}], [{"id": 101}], [{"id": 201}])
before, after = [], []
for i in range(3):
    inputs = copy.deepcopy(fixture)
    start = time.perf_counter()
    expected = sequential(*inputs)
    before.append(time.perf_counter() - start)

    inputs = copy.deepcopy(fixture)
    start = time.perf_counter()
    actual = run_pipeline(*inputs)
    after.append(time.perf_counter() - start)
    assert actual == expected
    assert all(o["flagged"] for o in actual[2])
    print(f"Trial {i+1}: before={before[-1]:.6f}s after={after[-1]:.6f}s; outputs match", flush=True)

b, a = statistics.mean(before), statistics.mean(after)
print(f"Mean before: {b:.6f}s")
print(f"Mean after: {a:.6f}s")
print(f"Time saved: {b-a:.6f}s")
print(f"Runtime reduction: {(b-a)/b*100:.4f}%")
print(f"Speedup: {b/a:.4f}x")
```

## Captured terminal results

```text
Trial 1: before=3.000393s after=2.001570s; outputs match
Trial 2: before=3.000401s after=2.000882s; outputs match
Trial 3: before=3.000477s after=2.000804s; outputs match
Mean before: 3.000423s
Mean after: 2.001085s
Time saved: 0.999338s
Runtime reduction: 33.3066%
Speedup: 1.4994x
```
