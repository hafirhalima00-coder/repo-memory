"""Price rules: coupons and tax. Kept apart so the rules can change safely."""

from app.models import Cart
from app.settings import TAX_RATE

COUPONS = {
    "WELCOME10": ("percent", 10),
    "SAVE5": ("cents", 500),
    "FREESHIP": ("shipping", 0),
}


def coupon_discount(cart: Cart, subtotal: int) -> int:
    """Return the discount in cents for the best coupon on the cart."""
    best = 0
    for code in cart.coupons:
        kind, value = COUPONS.get(code.upper(), ("cents", 0))
        if kind == "percent":
            best = max(best, subtotal * value // 100)
        elif kind == "cents":
            best = max(best, value)
    return min(best, subtotal)


def taxable_amount(subtotal: int, discount: int) -> int:
    return max(subtotal - discount, 0)


def tax(cart: Cart, subtotal: int, discount: int) -> int:
    return int(taxable_amount(subtotal, discount) * TAX_RATE)


def total(cart: Cart, subtotal: int) -> int:
    discount = coupon_discount(cart, subtotal)
    return taxable_amount(subtotal, discount) + tax(cart, subtotal, discount)
