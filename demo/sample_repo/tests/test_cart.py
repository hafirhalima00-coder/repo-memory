"""Tests for cart totals and price rules."""

from app import cart, pricing
from app.models import Cart, Product

MUG = Product(sku="MUG-1", name="Mug", price_cents=1200)
PEN = Product(sku="PEN-1", name="Pen", price_cents=250)


def test_subtotal_adds_lines():
    basket = Cart()
    cart.add_product(basket, MUG, 2)
    cart.add_product(basket, PEN, 3)
    assert cart.subtotal(basket) == 3150


def test_same_sku_merges():
    basket = Cart()
    cart.add_product(basket, MUG)
    cart.add_product(basket, MUG, 2)
    assert len(basket.items) == 1
    assert basket.items[0].quantity == 3


def test_percent_coupon():
    basket = Cart(coupons=["WELCOME10"])
    basket.add(MUG, 2)
    assert pricing.coupon_discount(basket, 2400) == 240


def test_total_includes_tax():
    basket = Cart()
    basket.add(PEN, 4)
    assert pricing.total(basket, cart.subtotal(basket)) == 1190
