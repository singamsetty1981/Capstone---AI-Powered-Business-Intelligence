"""Generate the deterministic synthetic retail dataset used by InsightForge."""

import csv
import random
from datetime import date, timedelta
from pathlib import Path

random.seed(2026)
OUT = Path(__file__).parent / "data" / "sales.csv"
OUT.parent.mkdir(parents=True, exist_ok=True)

products = {
    "Aurora Headphones": ("Electronics", 89.99),
    "Pulse Smartwatch": ("Electronics", 149.99),
    "BrewMate Coffee Maker": ("Home", 79.50),
    "Cedar Desk Lamp": ("Home", 42.00),
    "Trailblazer Backpack": ("Outdoor", 64.95),
    "Summit Water Bottle": ("Outdoor", 24.00),
}
regions = ["Northeast", "Southeast", "Midwest", "Southwest", "West"]
genders = ["Female", "Male", "Non-binary"]
weights = [0.48, 0.47, 0.05]
start = date(2025, 1, 1)
rows = []
for i in range(1, 1801):
    order_day = start + timedelta(days=random.randrange(365))
    product = random.choice(list(products))
    category, price = products[product]
    quantity = random.choices([1, 2, 3, 4], weights=[.60, .25, .11, .04])[0]
    seasonality = 1.18 if order_day.month in (11, 12) else 1.0
    discount = random.choices([0, .05, .10, .15, .20], weights=[.52, .18, .16, .10, .04])[0]
    revenue = round(quantity * price * (1 - discount) * seasonality, 2)
    rows.append({
        "transaction_id": f"IF-{i:05d}", "order_date": order_day.isoformat(),
        "product": product, "category": category, "region": random.choice(regions),
        "customer_id": f"C{random.randrange(1, 401):04d}",
        "age": random.randint(18, 75), "gender": random.choices(genders, weights=weights)[0],
        "quantity": quantity, "unit_price": f"{price:.2f}", "discount_pct": f"{discount:.2f}",
        "revenue": f"{revenue:.2f}",
    })

with OUT.open("w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)
print(f"Wrote {len(rows)} deterministic sample orders to {OUT}")
