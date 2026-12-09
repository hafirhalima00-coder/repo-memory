"""Cart operations: adding items, summing lines, checking out."""

from app import pricing
from app.models import Cart, Product
from app.utils import format_cents


class CartError(ValueError):
    pass


def add_product(cart: Cart, product: Product, quantity: int = 1) -> None:
    if quantity < 1:
        raise CartError("quantity must be at least 1")
    for item in cart.items:
        if item.product.sku == product.sku:
            item.quantity += quantity
            return
    cart.add(product, quantity)


def subtotal(cart: Cart) -> int:
    return sum(item.subtotal for item in cart.items)


def summary(cart: Cart) -> dict:
    base = subtotal(cart)
    return {
        "items": len(cart.items),
        "subtotal": format_cents(base),
        "total": format_cents(pricing.total(cart, base)),
    }
