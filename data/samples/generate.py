"""Write sales_sample.csv: three years of synthetic sales with a few deliberately bad rows.

The data is invented and repeatable (fixed seed). Run: python data/samples/generate.py
"""
import csv
import random
from datetime import date, timedelta
from pathlib import Path

PRODUCTS = {
    "Stationery": {"Notebook": 60, "Gel pen": 20, "Marker set": 180},
    "Electronics": {"USB cable": 250, "Mouse": 550, "Keyboard": 900},
    "Home": {"Water bottle": 320, "Desk lamp": 780},
}
REGIONS = ["Tamil Nadu", "Karnataka", "Kerala", "Telangana", "Maharashtra"]
START, DAYS = date(2023, 12, 1), 1096
HEADER = ["Order ID", "Order Date", "Customer ID", "Product", "Category", "Region", "Quantity", "Unit Price", "Sales"]


def build_rows(seed: int = 42) -> list[list]:
    rng = random.Random(seed)
    catalogue = [(category, name, price) for category, items in PRODUCTS.items() for name, price in items.items()]
    customers = [f"C{n:04d}" for n in range(1, 401)]
    # Some customers stop buying part way through, which churn prediction needs.
    last_day = {c: DAYS if rng.random() > 0.3 else rng.randint(60, DAYS) for c in customers}
    rows = []
    order = 1000
    for offset in range(DAYS):
        day = START + timedelta(days=offset)
        growth = 1 + offset / DAYS * 0.6
        season = 1.6 if day.month in (10, 11) else 1.0
        weekend = 1.25 if day.weekday() >= 5 else 1.0
        active = [c for c in customers if last_day[c] >= offset]
        for _ in range(round(rng.uniform(4, 8) * growth * season * weekend)):
            order += 1
            category, product, price = rng.choice(catalogue)
            quantity = rng.randint(1, 6)
            rows.append([
                f"SO-{order}", day.strftime("%d/%m/%Y"), rng.choice(active), product, category,
                rng.choice(REGIONS), quantity, price, quantity * price,
            ])
    for position, quantity in ((2000, 60), (4500, 45)):  # bulk orders, for anomaly detection
        rows[position][6], rows[position][8] = quantity, quantity * rows[position][7]
    rows.insert(10, list(rows[9]))  # exact duplicate
    rows.insert(20, [""] * len(HEADER))  # empty row
    rows[30][1] = "not a date"
    rows[40][8] = "N/A"
    return rows


if __name__ == "__main__":
    target = Path(__file__).with_name("sales_sample.csv")
    with target.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(HEADER)
        writer.writerows(build_rows())
