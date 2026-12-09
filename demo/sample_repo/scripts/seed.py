"""Load the demo catalog into the local store."""

import json

from app.models import Product

CATALOG = {
    "MUG-1": {"name": "Mug", "price_cents": 1200},
    "PEN-1": {"name": "Pen", "price_cents": 250},
}


def seed(path: str = "catalog.json") -> None:
    products = {sku: Product(sku=sku, **row) for sku, row in CATALOG.items()}
    with open(path, "w", encoding="utf-8") as handle:
        json.dump({p.sku: {"name": p.name, "price_cents": p.price_cents}
                   for p in products.values()}, handle, indent=2)


if __name__ == "__main__":
    seed()
