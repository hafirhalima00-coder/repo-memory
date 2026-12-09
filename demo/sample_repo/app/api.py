"""HTTP layer: turns requests into cart, pricing and payment calls."""

import json

from app import cart, payments, pricing
from app.models import Cart, Product
from app.settings import CATALOG_PATH


class Service:
    def __init__(self, catalog: dict[str, Product]):
        self.catalog = catalog
        self.carts: dict[str, Cart] = {}

    def handle(self, method: str, path: str, body: dict) -> tuple[int, dict]:
        if method == "POST" and path == "/cart/items":
            return self.add_item(body)
        if method == "GET" and path.startswith("/cart/"):
            return self.show(path.rsplit("/", 1)[-1])
        if method == "POST" and path == "/checkout":
            return self.checkout(body)
        return 404, {"error": "not found"}

    def add_item(self, body: dict) -> tuple[int, dict]:
        session = body["session"]
        product = self.catalog[body["sku"]]
        cart.add_product(self.carts.setdefault(session, Cart()), product, body.get("qty", 1))
        return 200, cart.summary(self.carts[session])

    def show(self, session: str) -> tuple[int, dict]:
        current = self.carts.get(session)
        if current is None:
            return 404, {"error": "empty cart"}
        return 200, cart.summary(current)

    def checkout(self, body: dict) -> tuple[int, dict]:
        current = self.carts[body["session"]]
        base = cart.subtotal(current)
        total = pricing.total(current, base)
        return 200, payments.capture(current, total, body.get("token", ""))

    def serve(self) -> None:
        print("serving", len(self.catalog), "products")


def create_service(catalog_path: str) -> Service:
    with open(catalog_path, encoding="utf-8") as handle:
        raw = json.load(handle)
    catalog = {sku: Product(sku=sku, **row) for sku, row in raw.items()}
    return Service(catalog)
