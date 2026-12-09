"""Domain models shared by every module."""

from dataclasses import dataclass, field


@dataclass
class Product:
    sku: str
    name: str
    price_cents: int


@dataclass
class LineItem:
    product: Product
    quantity: int = 1

    @property
    def subtotal(self) -> int:
        return self.product.price_cents * self.quantity


@dataclass
class Cart:
    items: list[LineItem] = field(default_factory=list)
    coupons: list[str] = field(default_factory=list)

    def add(self, product: Product, quantity: int = 1) -> None:
        self.items.append(LineItem(product, quantity))

    def is_empty(self) -> bool:
        return not self.items
